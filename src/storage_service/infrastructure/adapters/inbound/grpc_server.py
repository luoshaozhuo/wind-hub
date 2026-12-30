"""StorageService gRPC handlers: typed Contracts RPC and scoped token authority."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import math
import os
import re
import stat
import time
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from functools import wraps
from pathlib import Path
from threading import Event
from typing import Any, BinaryIO, TypeVar, cast

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import storage_service_pb2 as pb
from contracts import storage_service_pb2_grpc as rpc
from core.configuration.record_catalog import Catalog
from core.domain.kafka_wire import WideDataLevel
from storage_service.application.config import CallerPermission, StorageConfig
from storage_service.application.ingestion_contract import ConfigHistoryUnavailableError
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.application.tasks import AsyncStorageTasks, ExportQuotaExceededError
from storage_service.application.wide_aggregate import WideAggregationService
from storage_service.application.wide_group_query import (
    GroupedWideSelector,
    WideGroupedHistoryService,
)
from storage_service.application.wide_query import WideHistoryQueryService
from storage_service.domain.errors import (
    HistoryReplayUnavailableError,
    QueryRejectedError,
    TDengineSchemaConflictError,
)
from storage_service.domain.quality_bitmap import pack_quality_bitmap
from storage_service.domain.tasks import TaskRecord
from storage_service.domain.wide_schema import WideSchema
from storage_service.infrastructure.adapters.outbound.control_trace import ControlTrace
from storage_service.infrastructure.adapters.outbound.kafka_consumer import (
    KafkaStorageConsumer,
)
from storage_service.infrastructure.adapters.outbound.metadata_store import (
    MetadataConflictError,
    MetadataStore,
)
from storage_service.infrastructure.adapters.outbound.tdengine_backend import TDengineBackend
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeTDengineBackup
from storage_service.infrastructure.run_records import METRICS, Tables
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver

T = TypeVar("T")
_LOG = logging.getLogger(__name__)


def _date(us: int) -> Timestamp:
    result = Timestamp()
    result.FromDatetime(datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us))
    return result


def _optional_date(value: str | None) -> Timestamp | None:
    if value is None:
        return None
    result = Timestamp()
    result.FromDatetime(datetime.fromisoformat(value))
    return result


def _us(timestamp: Timestamp) -> int:
    if timestamp.nanos % 1000 != 0:
        raise QueryRejectedError("timestamp exceeds TDengine microsecond precision")
    return timestamp.seconds * 1_000_000 + timestamp.nanos // 1000


class AuthenticationError(PermissionError):
    """Bearer credentials are absent or invalid."""


class AuthorizationError(PermissionError):
    """An authenticated caller lacks the required farm or operation scope."""


class AuthorizationPolicy:
    """Explicitly scoped tokens, with opt-in sanitized public health endpoints."""

    def __init__(self, config: StorageConfig) -> None:
        self._callers = list(config.auth.callers)
        farm = os.environ.get("WIND_HUB_STORAGE_EE_FARM_ID", "")
        if farm or os.environ.get("WIND_HUB_STORAGE_EE_TOKEN"):
            if farm not in config.allowed_wind_farms or not farm or farm == "*":
                raise ValueError("EE requires a single authorized Storage farm")
            self._callers.append(
                CallerPermission(
                    token_env="WIND_HUB_STORAGE_EE_TOKEN",
                    permissions=["storage.read"],
                    wind_farms=[farm],
                )
            )
        self._farms = frozenset(config.allowed_wind_farms)
        self._allow_unauthenticated_status = config.grpc.allow_unauthenticated_status
        supplied = [os.environ.get(caller.token_env) for caller in self._callers]
        if any(not token or len(token) < 32 for token in supplied):
            raise ValueError("all Storage caller tokens require 32+ bytes")
        if len(set(supplied)) != len(supplied):
            raise ValueError("Storage caller tokens must be distinct")

    def local_operator(self, context: grpc.aio.ServicerContext[Any, Any], owner: str) -> bool:
        """仅本机管理员可以获知宿主路径。"""
        peer = context.peer()
        return peer.startswith(("unix:", "ipv4:127.0.0.1:", "ipv6:[::1]:")) and any(
            c.token_env == owner and "storage.admin" in c.permissions for c in self._callers
        )

    def allow_public_status(self, context: grpc.aio.ServicerContext[Any, Any]) -> bool:
        """Only an explicitly enabled, credential-free status request is public."""
        if not self._allow_unauthenticated_status:
            return False
        headers = dict(context.invocation_metadata() or ())
        # A supplied but invalid credential is never treated as anonymous.
        return "authorization" not in headers

    def require(
        self,
        context: grpc.aio.ServicerContext[Any, Any],
        *,
        permission: str,
        farm: str | None,
        global_scope: bool = False,
    ) -> str:
        authorization = [v for k, v in context.invocation_metadata() or () if k == "authorization"]
        if len(authorization) != 1:
            raise AuthenticationError("one Bearer token required")
        header = authorization[0]
        if not isinstance(header, str) or not header.startswith("Bearer "):
            raise AuthenticationError("missing bearer authentication")
        candidate = header[7:]
        if not candidate or not candidate.isascii() or len(candidate) > 4096:
            raise AuthenticationError("invalid bearer token")
        for caller in self._callers:
            token = os.environ.get(caller.token_env)
            if not token or not hmac.compare_digest(candidate, token):
                continue
            if caller.token_env == "WIND_HUB_STORAGE_EE_TOKEN" and (
                not farm or permission != "storage.read"
            ):
                raise AuthorizationError("EE requires an explicit farm")
            authorized = permission in caller.permissions or "storage.admin" in caller.permissions
            if not authorized:
                raise AuthorizationError("missing Storage permission")
            if farm is None:
                if global_scope and "storage.admin" not in caller.permissions:
                    raise AuthorizationError("global operation requires Storage admin")
            elif farm not in self._farms:
                raise AuthorizationError("Storage is not provisioned for this wind farm")
            elif farm not in caller.wind_farms and not (
                "*" in caller.wind_farms and "storage.admin" in caller.permissions
            ):
                raise AuthorizationError("Storage farm scope does not match")
            return caller.token_env
        raise AuthenticationError("invalid bearer token")


def guarded(
    operation: Callable[..., Coroutine[Any, Any, T]],
) -> Callable[..., Coroutine[Any, Any, T]]:
    """Fail closed with stable gRPC statuses, hiding internal SQL and file paths."""

    @wraps(operation)
    async def call(
        self: StorageServicer,
        request: Any,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> T:
        try:
            return await operation(self, request, context)
        except grpc.RpcError:
            raise
        except AuthenticationError:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "Storage authentication failed")
            raise AssertionError("abort must terminate RPC") from None
        except AuthorizationError:
            await context.abort(grpc.StatusCode.PERMISSION_DENIED, "Storage authorization denied")
            raise AssertionError("abort must terminate RPC") from None
        except (QueryRejectedError, ValueError):
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid Storage request")
            raise AssertionError("abort must terminate RPC") from None
        except MetadataConflictError:
            await context.abort(grpc.StatusCode.ALREADY_EXISTS, "Storage idempotency conflict")
            raise AssertionError("abort must terminate RPC") from None
        except HistoryReplayUnavailableError:
            await context.abort(
                grpc.StatusCode.UNAVAILABLE, "Storage history is replaying Kafka offsets"
            )
            raise AssertionError("abort must terminate RPC") from None
        except TDengineSchemaConflictError as exc:
            self._metrics.record_schema_conflict()
            _LOG.warning("Storage physical/history schema rejected: %s", exc)
            await context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "Storage physical schema or historical conflict is invalid",
            )
            raise AssertionError("abort must terminate RPC") from None
        except ConfigHistoryUnavailableError:
            await context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "historical Configuration closure is unavailable",
            )
            raise AssertionError("abort must terminate RPC") from None
        except ExportQuotaExceededError:
            await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "Storage quota exceeded")
            raise AssertionError("abort must terminate RPC") from None
        except (OSError, TimeoutError, ConnectionError):
            await context.abort(grpc.StatusCode.UNAVAILABLE, "Storage dependency unavailable")
            raise AssertionError("abort must terminate RPC") from None
        except RuntimeError:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Storage operation not ready")
            raise AssertionError("abort must terminate RPC") from None

    return call


def _wide_selector(source: pb.StorageFilter) -> GroupedWideSelector:
    """Convert the frozen filter without accepting legacy narrow fields."""
    levels = {
        pb.STORAGE_DATA_LEVEL_RAW: WideDataLevel.RAW,
        pb.STORAGE_DATA_LEVEL_PROTOCOL: WideDataLevel.PROTOCOL,
        pb.STORAGE_DATA_LEVEL_BUSINESS: WideDataLevel.BUSINESS,
    }
    level = levels.get(source.data_level)
    if level is None or not source.HasField("start_time") or not source.HasField("end_time"):
        raise QueryRejectedError("Storage query requires level and UTC time range")
    return GroupedWideSelector(
        wind_farm_id=source.wind_farm_id,
        device_ids=tuple(source.device_ids),
        device_type=source.device_type,
        point_table_id=source.point_table_id,
        data_level=level,
        point_ids=tuple(source.point_ids),
        qualities=tuple(int(quality) for quality in source.qualities),
        start_time_us=_us(source.start_time),
        end_time_us=_us(source.end_time),
        schema_fingerprint=(
            source.schema_fingerprint if source.HasField("schema_fingerprint") else ""
        ),
    )


def _set_wide_value(target: pb.StorageValue, value: object, sql_type: str) -> None:
    """Bind one physical value without changing signedness or NULL presence."""
    if value is None:
        return
    if sql_type == "BOOL":
        if type(value) is not bool:
            raise TDengineSchemaConflictError("wide BOOL value is invalid")
        target.value_bool = value
    elif sql_type in {"TINYINT", "SMALLINT", "INT", "BIGINT"}:
        bits = {"TINYINT": 8, "SMALLINT": 16, "INT": 32, "BIGINT": 64}[sql_type]
        if type(value) is not int or not -(1 << (bits - 1)) <= value < (1 << (bits - 1)):
            raise TDengineSchemaConflictError("wide signed integer is outside its type")
        target.value_i64 = value
    elif sql_type.endswith(" UNSIGNED"):
        unsigned_bits = {
            "TINYINT UNSIGNED": 8,
            "SMALLINT UNSIGNED": 16,
            "INT UNSIGNED": 32,
            "BIGINT UNSIGNED": 64,
        }.get(sql_type)
        if unsigned_bits is None or type(value) is not int or not 0 <= value < (1 << unsigned_bits):
            raise TDengineSchemaConflictError("wide unsigned integer is outside its type")
        target.value_u64 = value
    elif sql_type in {"FLOAT", "DOUBLE"}:
        if type(value) not in (int, float) or (type(value) is int and abs(value) > 2**53):
            raise TDengineSchemaConflictError("wide floating-point value is invalid")
        try:
            numeric = float(cast(int | float, value))
        except OverflowError as exc:
            raise TDengineSchemaConflictError("wide floating-point value overflow") from exc
        if not math.isfinite(numeric) or (
            sql_type == "FLOAT" and abs(numeric) > 3.4028234663852886e38
        ):
            raise TDengineSchemaConflictError("wide floating-point value out of range")
        target.value_f64 = numeric
    elif sql_type.startswith("VARCHAR("):
        width = int(sql_type.removeprefix("VARCHAR(").removesuffix(")"))
        if type(value) is not str or len(value.encode("utf-8")) > width:
            raise TDengineSchemaConflictError("wide text is outside its declared width")
        target.value_text = value
    elif sql_type.startswith("VARBINARY("):
        width = int(sql_type.removeprefix("VARBINARY(").removesuffix(")"))
        if not isinstance(value, bytes | bytearray | memoryview) or len(value) > width:
            raise TDengineSchemaConflictError("wide binary value is invalid")
        target.payload_bytes = bytes(value)
    else:
        raise TDengineSchemaConflictError("unsupported physical wide column type")


def _task(
    record: TaskRecord, *, artifact_path: str = "", integrity_verified: bool = False
) -> pb.StorageTask:
    code = pb.StorageTaskState.Value(f"STORAGE_TASK_STATE_{record.state}")
    result = pb.StorageTask(
        task_id=record.task_id,
        state=code,
        artifact_id=record.artifact_id,
        artifact_path=artifact_path,
        integrity_verified=integrity_verified,
        size_bytes=record.size_bytes,
        sha256=record.sha256,
        error_code=record.error_code,
        message=record.message,
    )
    created = _optional_date(record.created_at)
    finished = _optional_date(record.finished_at)
    if created is not None:
        result.created_at.CopyFrom(created)
    if finished is not None:
        result.finished_at.CopyFrom(finished)
    return result


_EXPORT_TTL = timedelta(minutes=10)
_BLOCK_BYTES = 1024 * 1024


def _require_current(record: TaskRecord) -> None:
    if record.state != "SUCCEEDED" or record.kind != "EXPORT" or not record.finished_at:
        raise RuntimeError("export not ready")
    finished = datetime.fromisoformat(record.finished_at)
    if finished.tzinfo is None or not timedelta(0) <= datetime.now(UTC) - finished < _EXPORT_TTL:
        raise RuntimeError("export expired")


@contextmanager
def _export_handle(root: Path, record: TaskRecord) -> Iterator[BinaryIO]:
    """目录和文件分别以只读句柄固定，拒绝符号链接、硬链接和非普通文件。"""
    _require_current(record)
    if re.fullmatch(r"[0-9a-f]{32}\.(csv|json|zip)", record.artifact_id) is None:
        raise RuntimeError("invalid export identity")
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(
            record.artifact_id, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory
        )
    finally:
        os.close(directory)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_size != record.size_bytes
        ):
            raise RuntimeError("export file identity mismatch")
        yield stream


def _verify_export_file(root: Path, record: TaskRecord) -> str:
    with _export_handle(root, record) as stream:
        checksum = hashlib.sha256()
        while data := stream.read(_BLOCK_BYTES):
            checksum.update(data)
        digest = checksum.hexdigest()
    if not hmac.compare_digest(digest, record.sha256):
        raise RuntimeError("Storage export integrity verification failed")
    return str(root / record.artifact_id)


def _verify_backup_directory(root: Path, record: TaskRecord) -> str:
    """Verify the native manifest and historical interpretation closure."""
    if root.is_symlink() or re.fullmatch(r"[0-9a-f]{32}", record.artifact_id) is None:
        raise RuntimeError("Storage backup artifact identity is invalid")
    artifact = root / record.artifact_id
    size, digest = NativeTDengineBackup.verify_manifest(
        artifact, database=WideSchema.database_name(record.wind_farm_id)
    )
    if size != record.size_bytes or not hmac.compare_digest(digest, record.sha256):
        raise RuntimeError("Storage backup integrity verification failed")
    return str(artifact)


class StorageServicer(rpc.StorageServiceServicer):
    """Storage transport delegates all persistence and semantic policy to services."""

    def __init__(
        self,
        *,
        config: StorageConfig,
        metadata: MetadataStore,
        wide_query: WideHistoryQueryService,
        wide_aggregation: WideAggregationService,
        grouped_query: WideGroupedHistoryService,
        jobs: AsyncStorageTasks,
        point_tables: CurrentStorageResolver,
        consumer: KafkaStorageConsumer,
        cursor_secret: bytes,
        config_status: Callable[[], str],
        metrics: StorageRuntimeMetrics,
        backend: TDengineBackend,
        trace_periods: dict[tuple[str, str, str, str], int] | None = None,
    ) -> None:
        self._backend = backend
        self.trace = ControlTrace(
            config.service_id,
            config.tdengine.database.keep,
            cursor_secret,
            trace_periods,
            config.query.max_range_days,
        )
        self._auth = AuthorizationPolicy(config)
        self._config = config
        self._metadata = metadata
        self._wide_query = wide_query
        self._grouped_query = grouped_query
        self._wide_aggregation = wide_aggregation
        self._jobs = jobs
        self._point_tables = point_tables
        self._consumer = consumer
        if len(cursor_secret) < 32:
            raise ValueError("Storage cursor secret needs 256 bits")
        self._secret = cursor_secret
        self._config_status = config_status
        self._metrics = metrics
        self._started_at = datetime.now(UTC)

    async def ReadExport(
        self, request: pb.ExportReadRequest, context: grpc.aio.ServicerContext[Any, Any]
    ) -> AsyncIterator[pb.ExportBlock]:
        """先验证成功工件，再在同一只读句柄上连续发送并复核完整性。"""
        try:
            owner = self._auth.require(
                context, permission="storage.export", farm=request.wind_farm_id
            )
            if not request.task_id or not request.artifact_id or not request.wind_farm_id:
                raise ValueError("missing export identity")
            record = await asyncio.to_thread(self._jobs.get_export, request.task_id, owner_id=owner)
            if (
                record is None
                or record.wind_farm_id != request.wind_farm_id
                or record.artifact_id != request.artifact_id
                or record.owner_id != owner
                or record.kind != "EXPORT"
            ):
                await context.abort(grpc.StatusCode.NOT_FOUND, "export not visible")
                return
            with _export_handle(self._config.export.root, record) as stream:
                for verify in (True, False):
                    offset = 0
                    digest = hashlib.sha256()
                    while True:
                        if context.cancelled():
                            raise asyncio.CancelledError
                        if (
                            self._auth.require(
                                context, permission="storage.export", farm=record.wind_farm_id
                            )
                            != owner
                        ):
                            raise AuthorizationError("owner changed")
                        _require_current(record)
                        data = await asyncio.to_thread(stream.read, _BLOCK_BYTES)
                        if not data:
                            break
                        if offset + len(data) > record.size_bytes:
                            raise RuntimeError("export length changed")
                        digest.update(data)
                        if not verify:
                            yield pb.ExportBlock(offset=offset, data=data)
                        offset += len(data)
                    if offset != record.size_bytes or not hmac.compare_digest(
                        digest.hexdigest(), record.sha256
                    ):
                        await context.abort(grpc.StatusCode.DATA_LOSS, "export integrity mismatch")
                        return
                    if verify:
                        await asyncio.to_thread(stream.seek, 0)
        except AuthenticationError:
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "Storage authentication failed")
        except AuthorizationError:
            await context.abort(grpc.StatusCode.PERMISSION_DENIED, "Storage authorization denied")
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid export request")
        except (RuntimeError, FileNotFoundError):
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, "export not available")
        except OSError:
            await context.abort(grpc.StatusCode.UNAVAILABLE, "export read failed")

    @guarded
    async def QueryRunRecords(
        self, request: pb.RunRecordQuery, context: grpc.aio.ServicerContext[Any, Any]
    ) -> pb.RunRecordPage:
        """仅授权风场内的用户可按任务查询，禁止跨场回退。"""
        self._auth.require(context, permission="storage.read", farm=request.farm_id)

        cancelled = Event()

        def read() -> pb.RunRecordPage:
            root = Path(os.environ["WIND_HUB_RECORD_CATALOG"])
            catalog = Catalog.load(root)
            task = next((t for t in catalog.tasks if t.role == request.role), None)
            if catalog.farm != request.farm_id or task is None:
                raise ValueError("记录身份无效")
            table = Tables(root, catalog)
            try:
                rows = table.query(
                    task, request.from_us, request.to_us, request.record_id, request.limit or 50
                )
                page = pb.RunRecordPage(written=METRICS["written"], discarded=METRICS["discarded"])
                # 每行重算整页大小会反复遍历已有内容，先按净负载限流。
                remaining = 3_000_000
                iterator = iter(rows)
                while not cancelled.is_set():
                    row = next(iterator, None)
                    if row is None or cancelled.is_set():
                        break
                    payload = json.dumps(row, separators=(",", ":"), allow_nan=False)
                    remaining -= len(payload.encode("utf-8"))
                    if remaining < 0:
                        raise ValueError("请缩小查询范围")
                    page.records_json.append(payload)
                if page.ByteSize() > 3_000_000:
                    raise ValueError("请缩小查询范围")
                return page
            finally:
                table.close()

        try:
            return await asyncio.to_thread(read)
        finally:
            # 同步驱动由读取线程关闭，取消后不再继续拉取剩余记录。
            cancelled.set()

    @guarded
    async def QueryControl(
        self, request: pb.TraceQuery, context: grpc.aio.ServicerContext[Any, Any]
    ) -> pb.TracePage:
        """Return a farm-scoped frozen trace page."""
        owner = self._auth.require(context, permission="storage.read", farm=request.farm_id)
        result = await self._backend.run_trace(self.trace.read, request, owner, False)
        assert isinstance(result, pb.TracePage)
        return result

    @guarded
    async def QueryCoverage(
        self, request: pb.TraceQuery, context: grpc.aio.ServicerContext[Any, Any]
    ) -> pb.CoveragePage:
        """Report observed signal coverage by configuration generation."""
        owner = self._auth.require(context, permission="storage.read", farm=request.farm_id)
        result = await self._backend.run_trace(self.trace.read, request, owner, True)
        assert isinstance(result, pb.CoveragePage)
        return result

    async def _export_task_response(
        self, record: TaskRecord, context: grpc.aio.ServicerContext[Any, Any]
    ) -> pb.StorageTask:
        if record.state != "SUCCEEDED":
            return _task(record)
        path = await asyncio.to_thread(_verify_export_file, self._config.export.root, record)
        if not self._auth.local_operator(context, record.owner_id):
            path = ""
        return _task(record, artifact_path=path, integrity_verified=True)

    async def _backup_task_response(self, record: TaskRecord) -> pb.StorageTask:
        if record.state != "SUCCEEDED":
            return _task(record)
        path = await asyncio.to_thread(_verify_backup_directory, self._config.backup.root, record)
        return _task(record, artifact_path=path, integrity_verified=True)

    @guarded
    async def QuerySamples(
        self,
        request: pb.QuerySamplesRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.QuerySamplesResponse:
        """Return pinned device-wide schema groups without legacy narrow samples."""
        source = request.filter
        owner = self._auth.require(
            context,
            permission="storage.read",
            farm=source.wind_farm_id if request.HasField("filter") else None,
        )
        if (
            owner == "WIND_HUB_STORAGE_EE_TOKEN"
            and source.data_level != pb.STORAGE_DATA_LEVEL_BUSINESS
        ):
            raise AuthorizationError("EE requires business values")
        if not request.HasField("filter"):
            raise QueryRejectedError("Storage query filter is required")
        if self._consumer.recovering:
            raise HistoryReplayUnavailableError("Storage Kafka replay is not settled")
        selector = _wide_selector(source)
        level = selector.data_level
        page = await self._grouped_query.query(
            selector=selector,
            page_size=request.page_size or 200,
            page_token=request.page_token,
        )
        if self._consumer.recovering:
            raise HistoryReplayUnavailableError("Storage Kafka replay began during query")
        response = pb.QuerySamplesResponse(
            next_page_token=page.next_page_token, complete=page.complete
        )
        # EE 连续扫描只允许一台设备的固定点表；分页结束不等于测量已全部到达。
        evaluation = owner == "WIND_HUB_STORAGE_EE_TOKEN"
        if evaluation and (
            len(selector.device_ids) != 1 or not selector.point_table_id or not selector.point_ids
        ):
            raise QueryRejectedError("evaluation requires an explicit device, table and signals")
        previous = selector.start_time_us - 1
        for family in page.groups:
            if evaluation and (
                family.identity.device_id != selector.device_ids[0]
                or family.identity.wind_farm_id != selector.wind_farm_id
                or family.schema.point_table_id != selector.point_table_id
                or family.device_type != selector.device_type
            ):
                raise TDengineSchemaConflictError("evaluation source changed")
            if (
                selector.schema_fingerprint
                and family.schema.fingerprint != selector.schema_fingerprint
            ):
                raise TDengineSchemaConflictError("grouped query schema fingerprint mismatch")
            group = response.groups.add(
                wind_farm_id=family.identity.wind_farm_id,
                device_id=family.identity.device_id,
                device_type=family.device_type,
                point_table_id=family.schema.point_table_id,
                data_level=source.data_level,
                schema_fingerprint=family.schema.fingerprint,
            )
            columns = {column.point_id: column for column in family.schema.columns}
            for point_id in family.point_ids:
                column = columns[point_id]
                (
                    source_id,
                    business_id,
                    native_type,
                    unit,
                ) = await self._point_tables.get_wide_column_metadata(
                    point_table_id=family.schema.point_table_id,
                    physical_point_id=point_id,
                    data_level=level,
                )
                group.columns.add(
                    point_id=source_id,
                    business_point_id=business_id,
                    unit=unit,
                    data_type=native_type,
                    physical_name=column.column_name,
                )
            for row in family.rows:
                if evaluation and not previous < row.sample_time_us < selector.end_time_us:
                    raise TDengineSchemaConflictError(
                        "evaluation samples unordered or outside requested interval"
                    )
                previous = row.sample_time_us
                if len(row.points) != len(family.point_ids):
                    raise TDengineSchemaConflictError("incomplete physical row")
                result = group.rows.add()
                result.sample_time.CopyFrom(_date(row.sample_time_us))
                qualities: list[int] = []
                for expected, (point_id, value, quality) in zip(
                    family.point_ids, row.points, strict=True
                ):
                    if point_id != expected:
                        raise TDengineSchemaConflictError("wide point ordering mismatch")
                    qualities.append(int(quality))
                    typed = result.values.add()
                    _set_wide_value(typed, value, columns[point_id].sql_type)
                result.quality = pack_quality_bitmap(qualities)
        if response.ByteSize() > 4 * 1024 * 1024:
            await context.abort(
                grpc.StatusCode.RESOURCE_EXHAUSTED,
                "Storage grouped query response exceeds 4 MiB",
            )
            raise AssertionError("abort must terminate RPC") from None
        return response

    @guarded
    async def QueryAggregates(
        self,
        request: pb.QueryAggregatesRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.QueryAggregatesResponse:
        """Aggregate each pinned version independently with explicit Quality counts."""
        source = request.filter
        owner = self._auth.require(
            context,
            permission="storage.read",
            farm=source.wind_farm_id if request.HasField("filter") else None,
        )
        if owner == "WIND_HUB_STORAGE_EE_TOKEN":
            raise AuthorizationError("EE may query samples only")
        if not request.HasField("filter"):
            raise QueryRejectedError("Storage aggregation filter is required")
        if self._consumer.recovering:
            raise HistoryReplayUnavailableError("Storage Kafka replay is not settled")
        selector = _wide_selector(source)
        operations = {
            pb.STORAGE_AGGREGATION_COUNT: "count",
            pb.STORAGE_AGGREGATION_MIN: "min",
            pb.STORAGE_AGGREGATION_MAX: "max",
            pb.STORAGE_AGGREGATION_AVG: "avg",
        }
        operation = operations.get(request.aggregation)
        if operation is None:
            raise QueryRejectedError("Storage aggregate requires count/min/max/avg")
        page = await self._grouped_query.aggregate(
            selector=selector,
            operation=operation,
            window_ms=request.window_ms,
            page_size=request.page_size or 200,
            page_token=request.page_token,
        )
        if self._consumer.recovering:
            raise HistoryReplayUnavailableError("Storage replay began during aggregation")
        response = pb.QueryAggregatesResponse(
            next_page_token=page.next_page_token, complete=page.complete
        )
        for family in page.groups:
            physical = {column.point_id: column for column in family.schema.columns}
            for row in family.rows:
                column = physical[row.point_id]
                (
                    source_id,
                    business_id,
                    native_type,
                    unit,
                ) = await self._point_tables.get_wide_column_metadata(
                    point_table_id=family.schema.point_table_id,
                    physical_point_id=row.point_id,
                    data_level=selector.data_level,
                )
                item = response.items.add(
                    wind_farm_id=family.identity.wind_farm_id,
                    device_id=family.identity.device_id,
                    point_table_id=family.schema.point_table_id,
                    data_level=source.data_level,
                    schema_fingerprint=family.schema.fingerprint,
                    good_count=row.good_count,
                    missing_count=row.missing_count,
                    valid_count=row.valid_count,
                )
                item.window_start.CopyFrom(_date(row.start_us))
                item.window_end.CopyFrom(_date(row.end_us))
                item.column.CopyFrom(
                    pb.StorageColumn(
                        point_id=source_id,
                        business_point_id=business_id,
                        unit=unit,
                        data_type=native_type,
                        physical_name=column.column_name,
                    )
                )
                if row.result_kind == 1:
                    item.result.value_i64 = int(cast(int, row.result))
                elif row.result_kind == 2:
                    item.result.value_u64 = int(cast(int, row.result))
                elif row.result_kind == 3:
                    item.result.value_f64 = float(cast(float, row.result))
        if response.ByteSize() > 4 * 1024 * 1024:
            await context.abort(
                grpc.StatusCode.RESOURCE_EXHAUSTED,
                "Storage grouped aggregates exceed 4 MiB",
            )
            raise AssertionError("abort must terminate RPC") from None
        return response

    @guarded
    async def CreateExport(
        self,
        request: pb.CreateExportRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.StorageTask:
        """Create one idempotent export spanning pinned physical schema families."""
        source = request.filter
        owner = self._auth.require(
            context,
            permission="storage.export",
            farm=source.wind_farm_id if request.HasField("filter") else None,
        )
        if not request.HasField("filter"):
            raise QueryRejectedError("Storage export filter is required")
        selector = _wide_selector(source)
        if self._consumer.recovering:
            raise HistoryReplayUnavailableError("Storage history is unavailable during replay")
        record = await self._jobs.create_grouped_export(
            request_id=request.request_id,
            selector=selector,
            export_format=request.export_format,
            owner_id=owner,
        )
        return await self._export_task_response(record, context)

    @guarded
    async def GetExportTask(
        self,
        request: pb.GetStorageTaskRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.StorageTask:
        owner = self._auth.require(context, permission="storage.export", farm=None)
        record = self._jobs.get_export(request.task_id, owner_id=owner)
        if record is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "export task not visible")
        self._auth.require(context, permission="storage.export", farm=record.wind_farm_id)
        return await self._export_task_response(record, context)

    @guarded
    async def CreateBackup(
        self,
        request: pb.CreateBackupRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.StorageTask:
        self._auth.require(context, permission="storage.backup", farm=request.wind_farm_id)
        if self._consumer.recovering:
            await context.abort(
                grpc.StatusCode.UNAVAILABLE,
                "Storage history is unavailable during Kafka replay reconciliation",
            )
        if not self._config.backup.enabled:
            await context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "native TDengine backup is disabled until version-specific verification",
            )
            raise AssertionError("abort must terminate RPC") from None
        record = await self._jobs.create_backup(
            request_id=request.request_id,
            wind_farm_id=request.wind_farm_id,
            owner_id=self._auth.require(
                context, permission="storage.backup", farm=request.wind_farm_id
            ),
        )
        return await self._backup_task_response(record)

    @guarded
    async def GetBackupTask(
        self,
        request: pb.GetStorageTaskRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.StorageTask:
        owner = self._auth.require(context, permission="storage.backup", farm=None)
        record = self._jobs.get_backup(request.task_id, owner_id=owner)
        if record is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "backup task not visible")
        self._auth.require(context, permission="storage.backup", farm=record.wind_farm_id)
        return await self._backup_task_response(record)

    @guarded
    async def GetStorageStats(
        self,
        request: pb.GetStorageStatsRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.GetStorageStatsResponse:
        self._auth.require(
            context,
            permission="storage.inspect",
            farm=request.wind_farm_id or None,
            global_scope=True,
        )
        counters = self._metrics.snapshot()
        state = "REPLAYING" if self._consumer.recovering else self._config_status()
        response = pb.GetStorageStatsResponse(
            service_state=state,
            persisted_points_total=counters.persisted_points,
            persisted_rows_total=counters.persisted_rows,
            confirmed_records_total=counters.confirmed_records,
            buffer_rows=counters.buffer_rows,
            buffer_bytes=counters.buffer_bytes,
            replay_in_progress=self._consumer.recovering,
            write_unknown_total=counters.write_unknown,
            schema_conflicts_total=counters.schema_conflicts,
            active_queries=self._wide_query.active_queries,
            active_exports=self._jobs.active_exports,
            active_backups=self._jobs.active_backups,
        )
        for item in await self._consumer.snapshot_progress():
            progress = response.partitions.add(
                topic=item[0],
                partition=item[1],
                committed_next_offset=item[2],
                last_confirmed_offset=item[3],
                lag=item[4],
                block_reason=item[5],
                assignment_epoch=item[7],
            )
            if item[6] is not None:
                progress.blocked_offset = item[6]
        if response.service_state == "READY" and (
            any(item.block_reason for item in response.partitions)
            or self._metadata.list_blocked(page_size=1)
        ):
            response.service_state = "DEGRADED"
        return response

    @guarded
    async def ListBlockedPartitions(
        self,
        request: pb.ListBlockedPartitionsRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.ListBlockedPartitionsResponse:
        # Bad JSON may have no reliable farm ID. Only a global admin can inspect it.
        self._auth.require(context, permission="storage.operate", farm=None, global_scope=True)
        size = request.page_size or 100
        if not 1 <= size <= 1000:
            raise QueryRejectedError("blocked partition page_size must be 1..1000")
        after = self._decode_blocked_cursor(request.page_token)
        rows = self._metadata.list_blocked(page_size=size + 1, after=after)
        result = pb.ListBlockedPartitionsResponse(complete=len(rows) <= size)
        for topic, partition, offset, reason in rows[:size]:
            result.items.add(
                topic=topic,
                partition=partition,
                committed_next_offset=offset,
                last_confirmed_offset=offset - 1,
                blocked_offset=offset,
                block_reason=reason,
            )
        if len(rows) > size:
            topic, partition, _, _ = rows[size - 1]
            result.next_page_token = self._encode_blocked_cursor(topic, partition)
        return result

    @guarded
    async def RetryBlockedPartition(
        self,
        request: pb.RetryBlockedPartitionRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> pb.RetryBlockedPartitionResponse:
        self._auth.require(context, permission="storage.operate", farm=None, global_scope=True)
        if not request.request_id or request.partition < 0:
            raise QueryRejectedError("invalid blocked partition retry")
        accepted = await self._consumer.retry_blocked_partition(
            request_id=request.request_id,
            topic=request.topic,
            partition=request.partition,
            expected_offset=request.expected_blocked_offset,
        )
        if not accepted:
            await context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "blocked offset did not match expected value",
            )
        return pb.RetryBlockedPartitionResponse(accepted=True, result="RETRY_ACCEPTED")

    def _encode_blocked_cursor(self, topic: str, partition: int) -> str:
        raw = json.dumps(
            [topic, partition, int(time.time()) + 900],
            separators=(",", ":"),
        ).encode()
        return base64.urlsafe_b64encode(hmac.digest(self._secret, raw, "sha256") + raw).decode()

    def _decode_blocked_cursor(self, token: str) -> tuple[str, int] | None:
        if not token:
            return None
        if len(token) > 2048:
            raise QueryRejectedError("blocked partition cursor too long")
        try:
            payload = base64.b64decode(token.encode(), altchars=b"-_", validate=True)
            signature, body = payload[:32], payload[32:]
            if not hmac.compare_digest(signature, hmac.digest(self._secret, body, "sha256")):
                raise QueryRejectedError("blocked partition cursor HMAC invalid")
            item = json.loads(body)
            if (
                not isinstance(item, list)
                or len(item) != 3
                or not isinstance(item[0], str)
                or type(item[1]) is not int
                or type(item[2]) is not int
                or item[2] < time.time()
            ):
                raise QueryRejectedError("blocked partition cursor expired or malformed")
            return item[0], item[1]
        except (ValueError, UnicodeError, TypeError) as exc:
            raise QueryRejectedError("invalid blocked partition cursor") from exc
