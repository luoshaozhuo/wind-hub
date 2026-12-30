"""gRPC server for the current SQLite Configuration contract."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import uuid
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import closing
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from threading import Condition, RLock
from typing import Any, TypeVar

import grpc
from google.protobuf.any_pb2 import Any as ProtobufAny
from google.protobuf.timestamp_pb2 import Timestamp

from configuration_service.infrastructure.adapters.inbound.changes import ConfigurationWriter
from configuration_service.infrastructure.persistence.backup import (
    DatabaseTransfer,
    RestoreConflictError,
    _check_db,
    _required_tables,
    _required_views,
)
from configuration_service.infrastructure.persistence.inventory import validate_infrastructure
from configuration_service.infrastructure.persistence.record_tasks import manage
from configuration_service.infrastructure.persistence.resources import ResourceReader
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from configuration_service.infrastructure.persistence.view_snapshot import global_config_hash
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config
from contracts import configuration_pb2_grpc as config_rpc


def _now() -> Timestamp:
    value = Timestamp()
    value.FromDatetime(datetime.now(UTC))
    return value


_T = TypeVar("_T")


def _serialized(method: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(method)
    def invoke(self: Any, *args: object, **kwargs: object) -> object:
        with self._lock:
            return method(self, *args, **kwargs)

    return invoke


class ConfigurationRpcService(config_rpc.ConfigurationServiceServicer):
    """Expose current SQLite state without the legacy YAML repository."""

    def __init__(self, database: Path, admin_token: str) -> None:
        self._admin_token = admin_token
        self._database = database
        self._reader = ConfigurationReader(database)
        self._resources = ResourceReader(database)
        self._writer = ConfigurationWriter(database)
        self._lock = RLock()
        self._transfer = DatabaseTransfer(database, self._lock)
        self._status_listener: Callable[[], None] = lambda: None

    def set_status_listener(self, callback: Callable[[], None]) -> None:
        self._status_listener = callback

    def set_page_limit(self, value: int) -> None:
        self._resources.set_page_limit(value)

    def _require_admin(self, context: grpc.ServicerContext) -> None:
        """Authorize Configuration management RPCs; runtime DTO reads stay available."""
        values = [
            value for key, value in context.invocation_metadata() if key.lower() == "authorization"
        ]
        expected = f"Bearer {self._admin_token}"
        if (
            len(values) != 1
            or not isinstance(values[0], str)
            or not hmac.compare_digest(values[0], expected)
        ):
            context.abort(
                grpc.StatusCode.UNAUTHENTICATED,
                "Configuration administrator token required",
            )

    def GetServiceRuntimeConfig(
        self, request: config.GetServiceRuntimeConfigRequest, context: grpc.ServicerContext
    ) -> config.ServiceRuntimeConfigResponse:
        if (
            request.service_type
            not in {
                config.SERVICE_COLLECTOR,
                config.SERVICE_SINK,
                config.SERVICE_STORAGE,
                config.SERVICE_COMMANDER,
                config.SERVICE_GATEWAY,
                config.SERVICE_DATA_GENERATOR,
                config.SERVICE_ENERGY_MANAGER,
                config.SERVICE_ENERGY_EVALUATOR,
            }
            or not request.service_id.strip()
        ):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid Service type or ID")
        try:
            with self._lock:
                return self._reader.get_runtime_config(request.service_type, request.service_id)
        except LookupError as exc:
            context.abort(grpc.StatusCode.NOT_FOUND, str(exc))
        except ValueError as exc:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, str(exc))
        except sqlite3.Error as exc:
            context.abort(grpc.StatusCode.UNAVAILABLE, f"Configuration database unavailable: {exc}")
        raise AssertionError("unreachable")

    def _query(self, operation: Callable[[], _T], context: grpc.ServicerContext) -> _T:
        try:
            with self._lock:
                return operation()
        except LookupError as exc:
            context.abort(grpc.StatusCode.NOT_FOUND, str(exc))
        except ValueError as exc:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
        except sqlite3.Error as exc:
            context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))
        raise AssertionError("unreachable")

    def RecordTasks(
        self, request: config.RecordTaskRequest, context: grpc.ServicerContext
    ) -> config.RecordTaskList:
        self._require_admin(context)
        root = os.getenv("WIND_HUB_RECORD_CATALOG")
        if not root:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, "未配置运行记录目录")
        try:
            return self._query(lambda: manage(self._database, Path(str(root)), request), context)
        except OSError:
            context.abort(grpc.StatusCode.UNAVAILABLE, "运行记录目录不可用")
            raise AssertionError("abort must terminate RPC") from None

    def GetViewSchema(
        self, request: config.GetViewSchemaRequest, context: grpc.ServicerContext
    ) -> config.GetViewSchemaResponse:
        self._require_admin(context)
        return self._query(lambda: self._resources.view_schema(request), context)

    def GetSourceResource(
        self, request: config.GetSourceResourceRequest, context: grpc.ServicerContext
    ) -> config.SourceResourceResponse:
        self._require_admin(context)
        return self._query(lambda: self._resources.get_source(request.key), context)

    def ListSourceResources(
        self, request: config.ListSourceResourcesRequest, context: grpc.ServicerContext
    ) -> config.ListSourceResourcesResponse:
        self._require_admin(context)
        return self._query(lambda: self._resources.list_source(request), context)

    def GetResource(
        self, request: config.GetResourceRequest, context: grpc.ServicerContext
    ) -> config.ResourceResponse:
        self._require_admin(context)
        return self._query(lambda: self._resources.get_view(request.key), context)

    def ListResources(
        self, request: config.ListResourcesRequest, context: grpc.ServicerContext
    ) -> config.ListResourcesResponse:
        self._require_admin(context)
        return self._query(lambda: self._resources.list_view(request), context)

    def UpdateResources(
        self, request: config.UpdateResourcesRequest, context: grpc.ServicerContext
    ) -> config.UpdateResourcesResponse:
        self._require_admin(context)
        try:
            with self._lock:
                result = self._writer.update(request)
                self._status_listener()
                return result
        except PermissionError as exc:
            context.abort(grpc.StatusCode.PERMISSION_DENIED, str(exc))
        except LookupError as exc:
            context.abort(grpc.StatusCode.NOT_FOUND, str(exc))
        except ValueError as exc:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
        except sqlite3.IntegrityError as exc:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, str(exc))
        except sqlite3.Error as exc:
            context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))
        raise AssertionError("unreachable")

    def ExportDatabase(
        self, request: common.Empty, context: grpc.ServicerContext
    ) -> Iterator[config.DatabaseChunk]:
        self._require_admin(context)
        try:
            yield from self._transfer.export()
        except (sqlite3.Error, OSError, ValueError) as exc:
            context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))

    def RestoreDatabase(
        self, request_iterator: Iterator[config.DatabaseChunk], context: grpc.ServicerContext
    ) -> config.DatabaseRestoreResult:
        self._require_admin(context)
        try:

            def invalidate() -> None:
                # Executed by DatabaseTransfer under the same lock as the
                # verified database replacement; readers cannot see old cursors.
                self._writer.invalidate_after_restore()
                self._resources.invalidate_after_restore()
                self._status_listener()

            return self._transfer.restore(request_iterator, on_restored=invalidate)
        except RestoreConflictError as exc:
            context.abort(grpc.StatusCode.ABORTED, str(exc))
        except ValueError as exc:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
        except (sqlite3.Error, OSError) as exc:
            context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))
        raise AssertionError("unreachable")

    @_serialized
    def GetDatabaseInfo(
        self, request: common.Empty, context: grpc.ServicerContext
    ) -> config.DatabaseInfo:
        try:
            with closing(
                sqlite3.connect(f"file:{self._database.resolve()}?mode=ro", uri=True)
            ) as db:
                db.execute("BEGIN")
                version = db.execute("SELECT version FROM meta_db_version").fetchall()
                if version != [("wind-hub",)]:
                    context.abort(grpc.StatusCode.FAILED_PRECONDITION, "invalid Schema version")
                current_hash = global_config_hash(db)
            return config.DatabaseInfo(
                schema_version=version[0][0],
                database_size_bytes=self._database.stat().st_size,
                ready=True,
                config_hash=current_hash,
            )
        except (sqlite3.Error, OSError) as exc:
            context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))
        except ValueError as exc:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, str(exc))
        raise AssertionError("unreachable")

    @_serialized
    def CheckDatabase(
        self, request: common.Empty, context: grpc.ServicerContext
    ) -> config.DatabaseCheckResult:
        try:
            with closing(
                sqlite3.connect(f"file:{self._database.resolve()}?mode=ro", uri=True)
            ) as db:
                db.execute("PRAGMA foreign_keys=ON")
                inventory_error = ""
                try:
                    validate_infrastructure(db)
                except ValueError as exc:
                    inventory_error = str(exc)
                integrity = [row[0] for row in db.execute("PRAGMA integrity_check")]
                foreign_keys = list(db.execute("PRAGMA foreign_key_check"))
                version_rows = list(db.execute("SELECT version FROM meta_db_version"))
                existing_tables = {
                    row[0]
                    for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
                }
                existing_views = {
                    row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='view'")
                }
        except sqlite3.Error as exc:
            context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))
            raise AssertionError("unreachable") from exc
        required = _required_tables()
        missing = required - existing_tables
        missing_views = _required_views() - existing_views
        correct_version = len(version_rows) == 1 and version_rows[0][0] == "wind-hub"
        errors = [] if integrity == ["ok"] else integrity
        errors.extend(f"foreign key: {row}" for row in foreign_keys)
        errors.extend(f"missing table: {name}" for name in sorted(missing))
        errors.extend(f"missing view: {name}" for name in sorted(missing_views))
        if inventory_error:
            errors.append(inventory_error)
        if not correct_version:
            errors.append("incorrect database schema version")
        return config.DatabaseCheckResult(
            integrity_ok=integrity == ["ok"],
            foreign_keys_ok=not foreign_keys,
            schema_complete=not missing
            and not missing_views
            and correct_version
            and not inventory_error,
            schema_version=version_rows[0][0] if len(version_rows) == 1 else "",
            errors=errors,
        )


def _to_timestamp(value: datetime) -> Timestamp:
    stamp = Timestamp()
    stamp.FromDatetime(value)
    return stamp


def _status_frame(
    status: common.GetServiceStatusResponse, runtime_id: str, sequence: int
) -> common.WatchFrame:
    value = ProtobufAny()
    value.Pack(status)
    return common.WatchFrame(
        topic="service.status",
        runtime_instance_id=runtime_id,
        sequence=sequence,
        emitted_at=_now(),
        config_hash=status.config_hash,
        data=value,
    )


class ConfigurationCommonService(common_rpc.CommonServiceServicer):
    """Nine Common RPCs for the independently bootstrapped Configuration process."""

    def __init__(
        self,
        service_id: str,
        database: Path,
        lock: RLock,
        admin_token: str,
        bootstrap_loader: Callable[
            [], tuple[config.ConfigurationBootstrapConfig, tuple[object, ...]]
        ],
        on_page_limit: Callable[[int], None],
    ) -> None:
        self._service_id = service_id
        self._database = database
        self._lock = lock
        self._admin_token = admin_token
        self._bootstrap_loader = bootstrap_loader
        self._on_page_limit = on_page_limit
        self._bootstrap, self._immutable = bootstrap_loader()
        self._loaded_at = datetime.now(UTC)
        self._started_at = _now()
        self._runtime_id = uuid.uuid4().hex
        self._reload_result = common.RELOAD_RESULT_UNSPECIFIED
        self._reload_message = ""
        self._condition = Condition()
        self._epoch = 0
        self._subscribers = 0
        self._max_subscribers = 4
        self._events: deque[common.Event] = deque(maxlen=256)
        self._event_sequence = 0
        self._event_key = secrets.token_bytes(32)

    def _require_admin(self, context: grpc.ServicerContext) -> None:
        credentials = [
            value for key, value in context.invocation_metadata() if key.lower() == "authorization"
        ]
        if len(credentials) != 1 or not hmac.compare_digest(
            str(credentials[0]), f"Bearer {self._admin_token}"
        ):
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "Configuration administrator required")

    def notify_status_changed(self) -> None:
        """Coalesce changes rather than buffer an unbounded stream of events."""
        with self._condition:
            self._epoch += 1
            self._event_sequence += 1
            self._events.append(
                common.Event(
                    event_id=f"{self._runtime_id}:{self._event_sequence}",
                    timestamp=_now(),
                    severity="INFO",
                    source="configuration",
                    message="Configuration service state changed",
                )
            )
            self._condition.notify_all()

    def _config_hash(self) -> str:
        with closing(sqlite3.connect(f"file:{self._database.resolve()}?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            versions = db.execute("SELECT version FROM meta_db_version").fetchall()
            if versions != [("wind-hub",)]:
                raise ValueError("unsupported Configuration Schema version")
            return global_config_hash(db)

    def GetServiceInfo(
        self, request: common.Empty, context: grpc.ServicerContext
    ) -> common.GetServiceInfoResponse:
        return common.GetServiceInfoResponse(
            service_id=self._service_id,
            process_role="configuration",
            software_version="0.1.0",
            contract_version="1",
            started_at=self._started_at,
            runtime_instance_id=self._runtime_id,
        )

    @_serialized
    def GetServiceStatus(
        self, request: common.Empty, context: grpc.ServicerContext
    ) -> common.GetServiceStatusResponse:
        try:
            _check_db(self._database)
            current_hash = self._config_hash()
        except (sqlite3.Error, OSError, ValueError) as exc:
            return common.GetServiceStatusResponse(
                health="FAILED",
                runtime_state=common.RUNTIME_FAILED,
                observed_at=_now(),
                last_reload_result=self._reload_result,
                last_reload_message=str(exc),
            )
        return common.GetServiceStatusResponse(
            health="READY",
            runtime_state=common.RUNTIME_READY,
            config_hash=current_hash,
            config_loaded_at=_to_timestamp(self._loaded_at),
            observed_at=_now(),
            last_reload_result=self._reload_result,
            last_reload_message=self._reload_message,
        )

    @_serialized
    def GetMetrics(
        self, request: common.GetMetricsRequest, context: grpc.ServicerContext
    ) -> common.GetMetricsResponse:
        try:
            _check_db(self._database)
            size = self._database.stat().st_size
            return common.GetMetricsResponse(
                metrics=[
                    common.Metric(
                        name="configuration.database_bytes",
                        value=float(size),
                        unit="bytes",
                        sampled_at=_now(),
                    )
                ]
            )
        except (sqlite3.Error, OSError, ValueError) as exc:
            context.abort(grpc.StatusCode.UNAVAILABLE, str(exc))
        raise AssertionError("unreachable")

    def GetEvents(
        self, request: common.GetEventsRequest, context: grpc.ServicerContext
    ) -> common.GetEventsResponse:
        if request.page_size > 100 or len(request.filter) > 128:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid event query limits")
        start_time = (
            (request.from_time.seconds, request.from_time.nanos)
            if request.HasField("from_time")
            else None
        )
        end_time = (
            (request.to_time.seconds, request.to_time.nanos)
            if request.HasField("to_time")
            else None
        )
        try:
            if request.HasField("from_time"):
                request.from_time.ToDatetime(tzinfo=UTC)
            if request.HasField("to_time"):
                request.to_time.ToDatetime(tzinfo=UTC)
        except (ValueError, OverflowError) as exc:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, f"invalid event timestamp: {exc}")
        if start_time is not None and end_time is not None and start_time > end_time:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "event time range is reversed")
        scope = [start_time, end_time, request.filter]
        cursor = ""
        if request.page_token:
            try:
                if len(request.page_token) > 2048:
                    raise ValueError("oversized event cursor")
                raw = base64.b64decode(request.page_token, altchars=b"-_", validate=True)
                if len(raw) < 33:
                    raise ValueError("truncated event cursor")
                payload, mac = raw[:-32], raw[-32:]
                expected = hmac.new(self._event_key, payload, hashlib.sha256).digest()
                if not hmac.compare_digest(mac, expected):
                    raise ValueError("invalid event cursor signature")
                value = json.loads(payload)
                if value["scope"] != scope or not isinstance(value["cursor"], str):
                    raise ValueError("event cursor does not match query")
                cursor = value["cursor"]
            except (ValueError, KeyError, TypeError, UnicodeError) as exc:
                context.abort(grpc.StatusCode.INVALID_ARGUMENT, f"invalid event cursor: {exc}")
        with self._condition:
            events = list(self._events)
        if cursor and not any(event.event_id == cursor for event in events):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "expired event cursor")
        if cursor:
            events = events[
                next(index + 1 for index, event in enumerate(events) if event.event_id == cursor) :
            ]
        selected: list[common.Event] = []
        for event in events:
            instant = (event.timestamp.seconds, event.timestamp.nanos)
            if start_time is not None and instant < start_time:
                continue
            if end_time is not None and instant > end_time:
                continue
            filter_text = request.filter.casefold()
            if filter_text and not any(
                filter_text in item.casefold()
                for item in (event.severity, event.source, event.error_code, event.message)
            ):
                continue
            selected.append(event)
        size = request.page_size or 100
        response = common.GetEventsResponse(events=selected[:size])
        if len(selected) > size:
            payload = json.dumps(
                {"scope": scope, "cursor": selected[size - 1].event_id},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            signature = hmac.new(self._event_key, payload, hashlib.sha256).digest()
            response.next_page_token = base64.urlsafe_b64encode(payload + signature).decode("ascii")
        return response

    @_serialized
    def Diagnose(
        self, request: common.DiagnoseRequest, context: grpc.ServicerContext
    ) -> common.DiagnoseResponse:
        try:
            _check_db(self._database)
            self._config_hash()
        except (sqlite3.Error, OSError, ValueError) as exc:
            return common.DiagnoseResponse(
                overall_status="FAILED",
                stages=[
                    common.DiagnosticStage(
                        stage="SQLITE_CONFIGURATION",
                        status="FAIL",
                        error_code="SQLITE_INVALID",
                        message=str(exc),
                        observed_at=_now(),
                    )
                ],
            )
        return common.DiagnoseResponse(
            overall_status="READY",
            stages=[
                common.DiagnosticStage(
                    stage="SQLITE_CONFIGURATION", status="PASS", observed_at=_now()
                )
            ],
        )

    def GetCapabilities(
        self, request: common.Empty, context: grpc.ServicerContext
    ) -> common.GetCapabilitiesResponse:
        return common.GetCapabilitiesResponse(
            rpc_names=[
                "GetServiceInfo",
                "GetServiceStatus",
                "GetCapabilities",
                "GetMetrics",
                "GetEvents",
                "Diagnose",
                "GetConfig",
                "ReloadConfig",
                "Watch",
                "GetViewSchema",
                "GetServiceRuntimeConfig",
                "GetResource",
                "ListResources",
                "GetSourceResource",
                "ListSourceResources",
                "UpdateResources",
                "RecordTasks",
                "GetDatabaseInfo",
                "CheckDatabase",
                "ExportDatabase",
                "RestoreDatabase",
            ],
            features=["watch:service.status"],
        )

    @_serialized
    def GetConfig(
        self, request: common.Empty, context: grpc.ServicerContext
    ) -> common.GetConfigResponse:
        self._require_admin(context)
        try:
            current_hash = self._config_hash()
        except (sqlite3.Error, OSError, ValueError) as exc:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, str(exc))
            raise AssertionError("unreachable") from exc
        value = ProtobufAny()
        value.Pack(self._bootstrap)
        return common.GetConfigResponse(
            applied_config=value,
            config_hash=current_hash,
            config_loaded_at=_to_timestamp(self._loaded_at),
        )

    @_serialized
    def ReloadConfig(
        self, request: common.ReloadConfigRequest, context: grpc.ServicerContext
    ) -> common.ReloadConfigResponse:
        self._require_admin(context)
        if not request.request_id or len(request.request_id.encode("utf-8")) > 256:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid reload request_id")
        try:
            candidate, immutable = self._bootstrap_loader()
            if immutable != self._immutable:
                self._reload_result = common.RELOAD_RESTART_REQUIRED
                self._reload_message = "bootstrap resource change requires restart"
            elif candidate == self._bootstrap:
                self._reload_result = common.RELOAD_UNCHANGED
                self._reload_message = ""
            else:
                self._on_page_limit(candidate.page_size)
                self._bootstrap = candidate
                self._loaded_at = datetime.now(UTC)
                self._reload_result = common.RELOAD_APPLIED
                self._reload_message = ""
        except (OSError, ValueError) as exc:
            self._reload_result = common.RELOAD_FAILED
            self._reload_message = str(exc)
        self.notify_status_changed()
        try:
            current_hash = self._config_hash()
        except (sqlite3.Error, OSError, ValueError):
            current_hash = ""
        return common.ReloadConfigResponse(
            result=self._reload_result,
            config_hash=current_hash,
            message=self._reload_message,
        )

    def Watch(
        self, request: common.WatchRequest, context: grpc.ServicerContext
    ) -> Iterator[common.WatchFrame]:
        self._require_admin(context)
        if request.topic != "service.status" or request.HasField("filter"):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "unsupported Watch topic or filter")
        if request.min_emit_interval_ms > 60_000:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Watch interval exceeds limit")
        min_interval = max(0.1, request.min_emit_interval_ms / 1000)
        with self._condition:
            if self._subscribers >= self._max_subscribers:
                context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "Watch capacity exceeded")
            self._subscribers += 1
            observed_epoch = self._epoch
        try:
            sequence = 1
            current = self.GetServiceStatus(common.Empty(), context)
            yield _status_frame(current, self._runtime_id, sequence)
            while context.is_active():
                with self._condition:
                    if self._epoch == observed_epoch:
                        self._condition.wait(timeout=min_interval)
                    epoch = self._epoch
                if epoch == observed_epoch:
                    continue
                lost = max(0, epoch - observed_epoch - 1)
                observed_epoch = epoch
                if lost:
                    sequence += 1
                    yield common.WatchFrame(
                        topic="service.status",
                        runtime_instance_id=self._runtime_id,
                        sequence=sequence,
                        emitted_at=_now(),
                        gap=common.WatchGap(lost_count=lost, count_known=False, reason="coalesced"),
                    )
                sequence += 1
                current = self.GetServiceStatus(common.Empty(), context)
                yield _status_frame(current, self._runtime_id, sequence)
        finally:
            with self._condition:
                self._subscribers -= 1
