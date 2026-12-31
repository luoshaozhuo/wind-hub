"""TDengine 3.3.6 WebSocket adapter with typed STMT2 parameter binding.

All external connector calls are confined to this outbound adapter. It must pass
the target-version DDL/driver Spike before the service is marked operational.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import queue
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager, suppress
from importlib import import_module
from typing import Any, Protocol, TypeVar, cast

from core.domain.kafka_wire import WideDataLevel
from storage_service.application.config import StorageConfig
from storage_service.application.ingestion_contract import (
    WriteNotStartedError,
    WriteUnconfirmedError,
)
from storage_service.application.wide_query import WideHistoryFilter, WideHistoryRow
from storage_service.domain.errors import TDengineSchemaConflictError, WideTableNotCreatedError
from storage_service.domain.naming import StorageObjectNames
from storage_service.domain.quality_bitmap import unpack_quality_bitmap
from storage_service.domain.wide_record import WideRecord
from storage_service.domain.wide_row import bind_wide_row
from storage_service.domain.wide_schema import WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import (
    MetadataConflictError,
    MetadataStore,
)
from storage_service.infrastructure.adapters.outbound.tdengine_schema import (
    DatabaseRetention,
    create_database_sql,
)
from storage_service.infrastructure.adapters.outbound.wide_ddl import stable_ddl, subtable_ddl
from storage_service.infrastructure.adapters.outbound.wide_stmt2 import write_wide_stmt2


class _PreparedStatement(Protocol):
    def prepare(self, sql: str) -> None: ...
    def bind(self, params: list[object]) -> None: ...
    def execute(self) -> int: ...
    def close(self) -> None: ...


class _TaosConnection(Protocol):
    def query(self, sql: str) -> Any: ...
    def execute(self, sql: str) -> int: ...
    def stmt2_statement(self) -> _PreparedStatement: ...
    def close(self) -> None: ...


class _TaosModule(Protocol):
    def connect(
        self, *, user: str, password: str, host: str, port: int, read_timeout: str
    ) -> _TaosConnection: ...


_HOST_PORT = re.compile(r"(?P<host>[a-zA-Z0-9.-]+):(?P<port>[0-9]{1,5})\Z")
_LOG = logging.getLogger(__name__)
_LEVEL = {WideDataLevel.RAW: 1, WideDataLevel.PROTOCOL: 2, WideDataLevel.BUSINESS: 3}
_Result = TypeVar("_Result")


class _OperationLease:
    """标记调用方已离开；工作线程结束后必须销毁而非复用连接。"""

    def __init__(self, timeout_ms: int) -> None:
        self.timeout_s = timeout_ms / 1000
        self._deadline = time.monotonic() + self.timeout_s
        self._expired = threading.Event()
        self._execution_lock = threading.Lock()

    def begin_write(self, started: threading.Event) -> None:
        """与超时撤销互斥，确保过期线程绝不能在判定未发起后再执行。"""
        with self._execution_lock:
            if self.expired or time.monotonic() >= self._deadline:
                raise TimeoutError("TDengine lease expired before execute")
            started.set()

    @property
    def expired(self) -> bool:
        return self._expired.is_set()

    def expire(self) -> None:
        with self._execution_lock:
            self._expired.set()

    def remaining(self) -> float:
        remaining = self._deadline - time.monotonic()
        if self.expired or remaining <= 0:
            self.expire()
            raise TimeoutError("TDengine operation deadline exceeded")
        return remaining


class TDengineBackend:
    """有界 taosws 连接池；超时工作不得复用连接或无限增加线程。"""

    def __init__(self, *, config: StorageConfig, metadata: MetadataStore) -> None:
        self._config = config
        self._metadata = metadata
        self._driver: _TaosModule | None = None
        self._pool: queue.Queue[_TaosConnection] = queue.Queue(
            maxsize=config.tdengine.max_inflight_sql
        )
        self._pool_size = 0
        self._lock = threading.RLock()
        self._pool_changed = threading.Condition(self._lock)
        self._ddl_lock = threading.RLock()
        self._verified_tables: set[str] = set()
        self._wide_device_types: dict[str, str] = {}
        self._wide_statements: dict[int, OrderedDict[str, _PreparedStatement]] = {}
        self._wide_current_database: dict[int, str] = {}
        self._wide_stage_calls = 0
        self._wide_stage_rows = 0
        self._wide_stage_devices = 0
        self._wide_stage_totals: dict[str, float] = {
            "prepare": 0.0,
            "columns": 0.0,
            "bind": 0.0,
            "execute": 0.0,
        }
        self._wide_unknown_tables: set[str] = set()
        self._opening = False
        self._closed = False
        self._executor = ThreadPoolExecutor(
            max_workers=config.tdengine.max_inflight_sql,
            thread_name_prefix="storage-tdengine",
        )
        self._close_executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="storage-tdengine-close"
        )

    @staticmethod
    async def _await_bounded(future: Future[_Result], lease: _OperationLease) -> _Result:
        try:
            return await asyncio.wait_for(asyncio.wrap_future(future), timeout=lease.timeout_s)
        except TimeoutError as exc:
            lease.expire()
            future.cancel()
            raise TimeoutError("TDengine operation deadline exceeded") from exc
        except asyncio.CancelledError:
            lease.expire()
            future.cancel()
            raise

    async def _run_bounded(
        self, operation: Callable[..., _Result], *args: Any, **kwargs: Any
    ) -> _Result:
        """只等待到有界期限；线程超时不是 SQL 取消，由租约隔离其连接。"""
        lease = _OperationLease(self._config.tdengine.ingestion.write_timeout_ms)
        with self._lock:
            if self._closed:
                raise RuntimeError("TDengine adapter is closed")
            future = self._executor.submit(operation, *args, lease=lease, **kwargs)
        try:
            return await self._await_bounded(future, lease)
        except TimeoutError as exc:
            # 仅在本层持有真实线程租约时才能证明未执行，跨分片共享标志不可清空。
            lease.expire()
            started = kwargs.get("write_started")
            if isinstance(started, threading.Event) and not started.is_set():
                raise WriteNotStartedError("TDengine lease revoked before execute") from exc
            if isinstance(started, threading.Event) and not future.cancelled():
                # 已进入 execute 的任务仍持有物理表。只结算原调用，不再提交任何 SQL。
                # 未得到确定成功时由上层保留 UNKNOWN，绝不以未查到记录判成功。
                late = asyncio.wrap_future(future)
                done, _ = await asyncio.wait({late}, timeout=min(lease.timeout_s, 1.0))
                if done and not late.cancelled() and late.exception() is None:
                    _LOG.warning("TDengine late STMT2 completion confirmed on expired lease")
                    return late.result()
                if not done:
                    late.cancel()
            raise

    async def open(self) -> None:
        """Open the pool without keeping an unbounded native connect alive at exit.

        taosws.connect can hang before its read_timeout applies. Only pool
        initialization uses a daemon thread; steady-state SQL remains on the
        bounded executor and keeps its existing I/O settlement rules.
        """
        lease = _OperationLease(self._config.tdengine.ingestion.write_timeout_ms)
        result: Future[None] = Future()

        def connect_pool() -> None:
            if not result.set_running_or_notify_cancel():
                return
            try:
                self._open_sync(lease=lease)
            except BaseException as exc:
                result.set_exception(exc)
            else:
                result.set_result(None)

        with self._lock:
            if self._closed:
                raise RuntimeError("TDengine adapter is closed")
            threading.Thread(
                target=connect_pool,
                name="storage-tdengine-initial-connect",
                daemon=True,
            ).start()
        await self._await_bounded(result, lease)

    def _connect(self, module: _TaosModule) -> _TaosConnection:
        match = _HOST_PORT.fullmatch(self._config.tdengine.endpoint)
        if match is None:
            raise ValueError("TDengine endpoint must be hostname:port")
        host = match.group("host")
        port = int(match.group("port"))
        if not 1 <= port <= 65535:
            raise ValueError("invalid TDengine port")
        ref = self._config.tdengine.credential_ref.removeprefix("env:")
        user = os.environ.get("WIND_HUB_TDENGINE_USER")
        password = os.environ.get(ref)
        if not user or not password:
            raise ValueError("TDengine username or credential environment is missing")
        return module.connect(
            user=user,
            password=password,
            host=host,
            port=port,
            # taosws 将此 DSN 参数传给 WebSocket 请求/响应及结果拉取。
            read_timeout=str(
                max(1, (self._config.tdengine.ingestion.write_timeout_ms + 999) // 1000)
            ),
        )

    def _open_sync(self, *, lease: _OperationLease) -> None:
        module = cast(_TaosModule, import_module("taosws"))
        with self._lock:
            if self._closed:
                raise RuntimeError("TDengine adapter is closed")
            if self._opening or self._pool_size or self._driver is not None:
                raise RuntimeError("TDengine adapter is already open")
            self._opening = True
        opened: list[_TaosConnection] = []
        try:
            for _ in range(self._config.tdengine.max_inflight_sql):
                lease.remaining()
                opened.append(self._connect(module))
            with self._lock:
                if self._closed or lease.expired:
                    raise TimeoutError("TDengine open completed after its deadline")
                self._driver = module
                for conn in opened:
                    self._pool.put_nowait(conn)
                self._pool_size = len(opened)
        except BaseException:
            for conn in opened:
                conn.close()
            raise
        finally:
            with self._lock:
                self._opening = False

    async def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            # 关闭后禁止新工作及连接回池；重复关闭不再次提交执行器。
            self._closed = True
            self._driver = None
            self._verified_tables.clear()
            self._wide_device_types.clear()
            lease = _OperationLease(self._config.tdengine.ingestion.write_timeout_ms)
            # SQL 工作全部阻塞时，关闭仍须立即排空已空闲连接。
            future = self._close_executor.submit(self._close_sync, lease=lease)
        try:
            await self._await_bounded(future, lease)
        finally:
            with self._lock:
                # 无法强行杀死驱动线程；read_timeout 使其最终退出，容量始终有界。
                self._executor.shutdown(wait=False, cancel_futures=True)
                self._close_executor.shutdown(wait=False, cancel_futures=True)

    def _decrement_pool_size(self) -> None:
        with self._pool_changed:
            self._pool_size -= 1
            self._pool_changed.notify_all()

    def _close_sync(self, *, lease: _OperationLease) -> None:
        with self._lock:
            if self._closed and self._pool_size == 0:
                return
            self._closed = True
            self._driver = None
            self._verified_tables.clear()
            self._wide_device_types.clear()
        first_error: Exception | None = None
        while True:
            with self._pool_changed:
                if not self._pool_size:
                    break
                # 已取消的借用者直接销毁连接，不再回池。等待实际剩余数归零。
                try:
                    conn = self._pool.get_nowait()
                except queue.Empty:
                    self._pool_changed.wait(timeout=lease.remaining())
                    continue
            try:
                self._close_cached_statements(conn)
                conn.close()
            except Exception as exc:
                if first_error is None:
                    first_error = exc
            finally:
                self._decrement_pool_size()
        if first_error is not None:
            raise first_error

    def _acquire_connection(self, lease: _OperationLease) -> tuple[_TaosConnection, _TaosModule]:
        lease.remaining()
        with self._lock:
            driver = self._driver
            if self._closed or driver is None:
                raise RuntimeError("TDengine adapter is not open")
        try:
            connection = self._pool.get_nowait()
            return connection, driver
        except queue.Empty:
            pass

        with self._lock:
            if self._closed or self._driver is not driver:
                raise RuntimeError("TDengine adapter is not open")
            if self._pool_size < self._config.tdengine.max_inflight_sql:
                self._pool_size += 1
                create = True
            else:
                create = False
        if create:
            try:
                connection = self._connect(driver)
                if lease.expired or self._closed or self._driver is not driver:
                    raise TimeoutError("TDengine connection finished after its deadline")
                return connection, driver
            except BaseException:
                if "connection" in locals():
                    connection.close()
                self._decrement_pool_size()
                raise

        try:
            return self._pool.get(timeout=lease.remaining()), driver
        except queue.Empty as exc:
            raise TimeoutError("TDengine connection pool exhausted") from exc

    def _close_cached_statements(self, connection: _TaosConnection) -> None:
        with self._lock:
            statements: OrderedDict[str, _PreparedStatement] = self._wide_statements.pop(
                id(connection), OrderedDict()
            )
            self._wide_current_database.pop(id(connection), None)
        for statement in statements.values():
            try:
                statement.close()
            except Exception:
                _LOG.warning("failed to close prepared TDengine statement", exc_info=True)

    def _discard_connection(self, connection: _TaosConnection) -> None:
        try:
            self._close_cached_statements(connection)
            connection.close()
        except Exception:
            _LOG.warning("failed to close an unusable TDengine connection", exc_info=True)
        finally:
            self._decrement_pool_size()

    @contextmanager
    def _borrow_connection(
        self, *, lease: _OperationLease
    ) -> Iterator[tuple[_TaosConnection, _TaosModule]]:
        connection, driver = self._acquire_connection(lease)
        reusable = False
        try:
            yield connection, driver
            reusable = not lease.expired
        finally:
            with self._lock:
                can_return = reusable and not self._closed and self._driver is driver
                if can_return:
                    self._pool.put_nowait(connection)
            if not can_return:
                self._discard_connection(connection)

    @staticmethod
    def _identity_json(values: tuple[str, ...]) -> str:
        return json.dumps(values, ensure_ascii=False, separators=(",", ":"))

    def _reconcile_database_retention(
        self,
        connection: _TaosConnection,
        names: StorageObjectNames,
        retention: DatabaseRetention,
    ) -> None:
        """Only increase KEEP under explicit policy; shrink is fail-closed."""
        rows = list(connection.query(f"SHOW CREATE DATABASE {names.database}"))
        if len(rows) != 1 or len(rows[0]) < 2:
            raise TDengineSchemaConflictError("TDengine database readback failed")
        normalized = "".join(
            str(rows[0][-1]).upper().replace(chr(96), "").replace("'", "").replace('"', "").split()
        )
        if "PRECISIONUS" not in normalized:
            raise TDengineSchemaConflictError("database precision differs from us")
        expected_cachemodel = self._config.tdengine.database.cachemodel.upper()
        if f"CACHEMODEL{expected_cachemodel}" not in normalized:
            raise TDengineSchemaConflictError("database CACHEMODEL differs from configuration")
        database = self._config.tdengine.database
        for name, value in (
            ("VGROUPS", database.vgroups),
            ("BUFFER", database.buffer_mb),
            ("REPLICA", database.replica),
            ("COMP", database.comp),
            ("WAL_LEVEL", database.wal_level),
            ("WAL_FSYNC_PERIOD", database.wal_fsync_period_ms),
        ):
            if f"{name}{value}" not in normalized:
                raise RuntimeError(f"TDengine database parameter mismatch: {name}")
        duration = re.search(r"DURATION([1-9][0-9]*)D", normalized)
        keep = re.search(r"KEEP([1-9][0-9]*)D", normalized)
        if duration is None or keep is None:
            raise TDengineSchemaConflictError("database DURATION/KEEP unavailable")
        if int(duration.group(1)) != retention.duration_days:
            raise TDengineSchemaConflictError(
                "changing database DURATION requires a validated migration"
            )
        current_keep = int(keep.group(1))
        if current_keep == retention.keep_days:
            return
        if current_keep > retention.keep_days:
            raise TDengineSchemaConflictError(
                "retention shrink needs one-use authenticated database-specific evidence"
            )
        if not self._config.reconciliation.auto_alter:
            raise TDengineSchemaConflictError(
                "database KEEP increase requires reconciliation.auto_alter=true"
            )
        connection.execute(f"ALTER DATABASE {names.database} KEEP {retention.keep_days}d")
        after = list(connection.query(f"SHOW CREATE DATABASE {names.database}"))
        if len(after) != 1 or len(after[0]) < 2:
            raise TDengineSchemaConflictError("database KEEP ALTER readback failed")
        checked = "".join(
            str(after[0][-1]).upper().replace(chr(96), "").replace("'", "").replace('"', "").split()
        )
        if f"KEEP{retention.keep_days}D" not in checked:
            raise TDengineSchemaConflictError("database KEEP ALTER did not converge")

    async def ensure_wide_table(
        self,
        schema: WideSchema,
        *,
        wind_farm_id: str,
        device_id: str,
        device_type: str,
    ) -> None:
        """Create/verify a complete immutable wide-table family on first use."""
        target = f"{schema.database_name(wind_farm_id)}." f"{schema.subtable_name(device_id)}"
        with self._lock:
            if target in self._wide_unknown_tables:
                raise TDengineSchemaConflictError(
                    "wide DDL I/O is unresolved; require process isolation"
                )
            if target in self._verified_tables:
                if self._wide_device_types.get(target) != device_type:
                    raise TDengineSchemaConflictError("verified wide device type differs")
                return
        try:
            await self._run_bounded(
                self._ensure_wide_table_sync,
                schema=schema,
                wind_farm_id=wind_farm_id,
                device_id=device_id,
                device_type=device_type,
            )
        except TDengineSchemaConflictError:
            raise
        except BaseException:
            # Timed-out DDL may still own the connector thread.
            with self._lock:
                self._wide_unknown_tables.add(target)
            raise

    def _ensure_wide_table_sync(
        self,
        *,
        schema: WideSchema,
        wind_farm_id: str,
        device_id: str,
        device_type: str,
        lease: _OperationLease,
    ) -> None:
        database_name = schema.database_name(wind_farm_id)
        stable_name = schema.supertable_name()
        table_name = schema.subtable_name(device_id)
        qualified_name = f"{database_name}.{table_name}"
        if len(device_id.encode("utf-8")) > 128 or len(device_type.encode("utf-8")) > 64:
            raise ValueError("device TAG exceeds physical width")
        with self._ddl_lock, self._borrow_connection(lease=lease) as (connection, _):
            if qualified_name in self._verified_tables:
                return
            pinned = self._metadata.list_semantic_pins().get(schema.point_table_id)
            if pinned is None:
                raise TDengineSchemaConflictError(
                    "wide table lacks an immutable historical PointTable closure"
                )

            def identity(*parts: str) -> tuple[str, str]:
                content = self._identity_json(parts)
                return content, hashlib.sha256(content.encode("utf-8")).hexdigest()

            db_json, db_hash = identity(wind_farm_id)
            stable_json, stable_hash = identity(
                wind_farm_id,
                schema.point_table_id,
                schema.data_level.value,
                schema.fingerprint,
            )
            table_json, table_hash = identity(
                wind_farm_id,
                device_id,
                schema.point_table_id,
                schema.data_level.value,
                schema.fingerprint,
            )
            registrations = [
                self._metadata.reserve_object(
                    metadata_name,
                    digest,
                    description,
                    "windhub-database" if kind == "database" else schema.fingerprint,
                    physical_database=database_name,
                    stable_name=stable_name if kind != "database" else "",
                    table_name=table_name if kind == "table" else "",
                    closure_hash=db_hash if kind == "database" else stable_hash,
                )
                for kind, metadata_name, digest, description in (
                    ("database", database_name, db_hash, db_json),
                    ("stable", f"{database_name}.{stable_name}", stable_hash, stable_json),
                    ("table", f"{database_name}.{table_name}", table_hash, table_json),
                )
            ]
            names = StorageObjectNames(
                database=database_name,
                stable=stable_name,
                table=table_name,
                database_identity_sha256=db_hash,
                stable_identity_sha256=stable_hash,
                table_identity_sha256=table_hash,
            )
            retention = DatabaseRetention.parse(
                duration=self._config.tdengine.database.duration,
                keep=self._config.tdengine.database.keep,
            )
            lease.remaining()
            connection.execute(
                create_database_sql(
                    names,
                    retention,
                    cachemodel=self._config.tdengine.database.cachemodel,
                    vgroups=self._config.tdengine.database.vgroups,
                    buffer_mb=self._config.tdengine.database.buffer_mb,
                    replica=self._config.tdengine.database.replica,
                    comp=self._config.tdengine.database.comp,
                    wal_level=self._config.tdengine.database.wal_level,
                    wal_fsync_period_ms=self._config.tdengine.database.wal_fsync_period_ms,
                )
            )
            self._reconcile_database_retention(connection, names, retention)
            lease.remaining()
            connection.execute(stable_ddl(schema, database=database_name))
            lease.remaining()
            connection.execute(
                subtable_ddl(
                    schema,
                    database=database_name,
                    device_id=device_id,
                    device_type=device_type,
                )
            )
            self._verify_wide_table(
                connection,
                names=names,
                schema=schema,
                device_id=device_id,
                device_type=device_type,
            )
            for registration in registrations:
                self._metadata.mark_ready(registration, verified=True)
            with self._lock:
                self._verified_tables.add(qualified_name)
                self._wide_device_types[qualified_name] = device_type

    @staticmethod
    def _verify_wide_table(
        connection: _TaosConnection,
        *,
        names: StorageObjectNames,
        schema: WideSchema,
        device_id: str,
        device_type: str,
    ) -> None:
        """CREATE IF NOT EXISTS is not proof of type, length, or table ownership."""
        observed = list(connection.query(f"DESCRIBE {names.database}.{names.table}"))
        wanted = [
            ("ts", "TIMESTAMP"),
            *((column.column_name, column.sql_type) for column in schema.columns),
            ("quality", f"VARBINARY({schema.quality_bytes})"),
        ]
        if len(observed) not in (len(wanted), len(wanted) + 5):
            raise TDengineSchemaConflictError("wide-table column/tag count differs")
        for row, (name, sql_type) in zip(observed, wanted, strict=False):
            if str(row[0]).lower() != name:
                raise TDengineSchemaConflictError("wide-table column order differs")
            match = re.fullmatch(r"(.+?)\(([0-9]+)\)", sql_type)
            expected_type = sql_type if match is None else match.group(1)
            if str(row[1]).upper() != expected_type:
                raise TDengineSchemaConflictError(f"wide-table type mismatch: {name}")
            if match is not None:
                if len(row) < 3 or not str(row[2]).isdigit():
                    raise TDengineSchemaConflictError(f"wide-table width unknown: {name}")
                if int(row[2]) != int(match.group(2)):
                    raise TDengineSchemaConflictError(f"wide-table width mismatch: {name}")
        tag_rows = list(connection.query(f"SHOW TAGS FROM {names.database}.{names.table}"))
        expected_tags = (
            ("device_id", "VARCHAR(128)", device_id),
            ("device_type", "VARCHAR(64)", device_type),
            ("point_table_id", "VARCHAR(192)", schema.point_table_id),
            ("data_level", "TINYINT", str(_LEVEL[schema.data_level])),
            ("schema_fingerprint", "VARCHAR(64)", schema.fingerprint),
        )
        if len(tag_rows) != len(expected_tags):
            raise TDengineSchemaConflictError("wide-table immutable TAG count differs")
        for row, (tag_name, tag_type, tag_value) in zip(tag_rows, expected_tags, strict=True):
            if len(row) < 6:
                raise TDengineSchemaConflictError("wide-table TAG metadata is incomplete")
            table, database, stable = (str(item) for item in row[:3])
            if (
                table != names.table
                or database != names.database
                or stable != names.stable
                or str(row[3]).lower() != tag_name
                or str(row[4]).upper() != tag_type
                or str(row[5]) != tag_value
            ):
                raise TDengineSchemaConflictError(
                    f"wide-table TAG/parent ownership mismatch: {tag_name}"
                )

    async def insert_wide_batch(
        self,
        schema: WideSchema,
        records: Sequence[WideRecord],
    ) -> None:
        """Write a schema-family batch as sequential bounded STMT2 executions.

        Native STMT2 binds at most 1000 physical rows per execution; larger
        flushes run as ordered chunks so a replayed same-device backlog can
        never trip the connector limit and fence a healthy partition.
        """
        if not records:
            return
        limits = self._config.tdengine.ingestion
        if (
            len(records) > limits.batch_max_rows
            or len(records) * schema.declared_row_bytes > limits.batch_max_bytes
        ):
            raise ValueError("wide STMT2 batch exceeds physical row/byte budget")
        first = records[0]
        if any(row.wind_farm_id != first.wind_farm_id for row in records):
            raise ValueError("wide STMT2 batch cannot mix wind farms")
        database = schema.database_name(first.wind_farm_id)
        names = {f"{database}.{schema.subtable_name(row.device_id)}" for row in records}
        with self._lock:
            if not names.issubset(self._verified_tables):
                raise TDengineSchemaConflictError("wide target has not been verified")
            if names.intersection(self._wide_unknown_tables):
                # UNKNOWN is not a permanent Schema mismatch. Retain the
                # physical table fence and retry only after verified I/O
                # settlement; never commit this Kafka prefix.
                raise WriteUnconfirmedError("prior wide I/O remains UNKNOWN")
            device_types = {
                row.device_id: self._wide_device_types[
                    f"{database}.{schema.subtable_name(row.device_id)}"
                ]
                for row in records
            }
        try:
            for start in range(0, len(records), 1000):
                write_started = threading.Event()
                chunk = tuple(records[start : start + 1000])
                returned = threading.Event()
                try:
                    await self._run_bounded(
                        self._insert_and_signal,
                        schema=schema,
                        records=chunk,
                        device_types=device_types,
                        write_started=write_started,
                        returned=returned,
                    )
                except Exception as failure:
                    if (
                        not returned.is_set()
                        or not write_started.is_set()
                        or isinstance(failure, TDengineSchemaConflictError | ValueError)
                    ):
                        raise
                    # 上一会话已销毁。只验证当前分片，绝不重发或推断空表代表失败。
                    confirmed = False
                    try:
                        async with asyncio.timeout(8.0):
                            for delay in (0.0, 0.25, 1.0, 2.0):
                                await asyncio.sleep(delay)
                                try:
                                    confirmed = await self._run_bounded(
                                        self._matches_chunk,
                                        schema=schema,
                                        records=chunk,
                                        device_types=device_types,
                                    )
                                except Exception as error:
                                    _LOG.warning(
                                        "STMT2 readback unavailable: %s", type(error).__name__
                                    )
                                else:
                                    break
                    except TimeoutError:
                        _LOG.warning("STMT2 readback budget exhausted")
                    if not confirmed:
                        raise
                    _LOG.warning(
                        "STMT2 exact readback confirmed rows=%d family=%s",
                        len(chunk),
                        schema.supertable_name(),
                    )
        except BaseException as exc:
            if (
                isinstance(exc, Exception)
                and not isinstance(exc, TimeoutError | TDengineSchemaConflictError | ValueError)
                and start == 0
                and not write_started.is_set()
            ):
                # A completed worker failed before entering native STMT2:
                # its failure is retryable without any competing prior write.
                raise WriteNotStartedError("TDengine statement execution was not started") from exc
            if start > 0 and isinstance(exc, WriteNotStartedError):
                with self._lock:
                    self._wide_unknown_tables.update(names)
                raise WriteUnconfirmedError("prior STMT2 chunks already executed") from exc
            # On timeout/cancellation the thread may still start its native
            # write after this coroutine returns. Always preserve the fence,
            # even if the event has not yet been published at observation time.
            with self._lock:
                self._wide_unknown_tables.update(names)
            if (
                (start > 0 or write_started.is_set())
                and isinstance(exc, Exception)
                and not isinstance(exc, OSError | WriteUnconfirmedError)
            ):
                # 原生驱动可在 execute 后抛出非 RuntimeError；此时也必须持久化分区围栏。
                _LOG.exception(
                    "STMT2 unresolved after execute family=%s tables=%d rows=%d",
                    schema.supertable_name(),
                    len(names),
                    len(records),
                )
                raise WriteUnconfirmedError(
                    f"TDengine execute outcome UNKNOWN: {type(exc).__name__}"
                ) from exc
            raise

    def _insert_and_signal(self, *, returned: threading.Event, **kwargs: Any) -> None:
        try:
            self._insert_wide_batch_sync(**kwargs)
        finally:
            returned.set()

    def _matches_chunk(
        self,
        *,
        schema: WideSchema,
        records: tuple[WideRecord, ...],
        device_types: dict[str, str],
        lease: _OperationLease,
    ) -> bool:
        """用独立会话匹配全列及原始质量位图，部分命中不释放任何位点。"""
        database = schema.database_name(records[0].wind_farm_id)
        expected: dict[str, dict[int, tuple[object, ...]]] = {}
        for row in records:
            bound = bind_wide_row(row, schema)
            target = expected.setdefault(schema.subtable_name(row.device_id), {})
            if bound.timestamp_us in target:
                return False
            target[bound.timestamp_us] = (
                *bound.values,
                bound.quality_bitmap,
                row.device_id,
                device_types[row.device_id],
                schema.point_table_id,
                _LEVEL[schema.data_level],
                schema.fingerprint,
            )
        columns = ", ".join(c.column_name for c in schema.columns)
        with self._borrow_connection(lease=lease) as (connection, _):
            for table, rows in expected.items():
                lease.remaining()
                times = ",".join(str(int(ts)) for ts in rows)
                sql = (
                    f"SELECT ts, {columns}, quality, device_id, device_type, point_table_id, "
                    f"data_level, schema_fingerprint FROM {database}.{table} "
                    f"WHERE ts IN ({times}) LIMIT {len(rows)+1}"
                )
                for raw in connection.query(sql):
                    ts = self._datetime_us(raw[0])
                    if rows.pop(ts, None) != tuple(raw[1:]):
                        return False
                if rows:
                    return False
        return True

    def _observe_wide_write(
        self,
        *,
        rows: int,
        devices: int,
        stages: dict[str, float],
    ) -> None:
        """Log bounded aggregate stage timings without per-row log overhead."""
        with self._lock:
            self._wide_stage_calls += 1
            self._wide_stage_rows += rows
            self._wide_stage_devices += devices
            for name in self._wide_stage_totals:
                self._wide_stage_totals[name] += stages.get(name, 0.0)
            if self._wide_stage_calls < 256:
                return
            calls = self._wide_stage_calls
            rows_total = self._wide_stage_rows
            devices_total = self._wide_stage_devices
            averages = {
                name: 1000 * elapsed / calls for name, elapsed in self._wide_stage_totals.items()
            }
            self._wide_stage_calls = 0
            self._wide_stage_rows = 0
            self._wide_stage_devices = 0
            for name in self._wide_stage_totals:
                self._wide_stage_totals[name] = 0.0
        _LOG.info(
            "Storage STMT2 256-write window: rows=%d devices=%d "
            "prepare_mean_ms=%.3f columns_mean_ms=%.3f "
            "bind_mean_ms=%.3f execute_mean_ms=%.3f",
            rows_total,
            devices_total,
            averages["prepare"],
            averages["columns"],
            averages["bind"],
            averages["execute"],
        )

    def _insert_wide_batch_sync(
        self,
        *,
        schema: WideSchema,
        records: Sequence[WideRecord],
        device_types: dict[str, str],
        write_started: threading.Event,
        lease: _OperationLease,
    ) -> None:
        database = schema.database_name(records[0].wind_farm_id)
        stable = schema.supertable_name()
        family = f"{database}.{stable}"
        stages: dict[str, float] = {}
        with self._borrow_connection(lease=lease) as (connection, driver):
            lease.remaining()
            connection_id = id(connection)
            with self._lock:
                current_database = self._wide_current_database.get(connection_id)
            if current_database != database:
                lease.remaining()
                connection.execute(f"USE {database}")
                with self._lock:
                    self._wide_current_database[connection_id] = database
            with self._lock:
                cached = self._wide_statements.setdefault(connection_id, OrderedDict())
                statement = cached.get(family)
                if statement is not None:
                    cached.move_to_end(family)
            if statement is None:
                candidate = connection.stmt2_statement()
                try:
                    placeholders = ", ".join("?" for _ in range(len(schema.columns) + 2))
                    tags = ", ".join("?" for _ in range(5))
                    prepare_started = time.perf_counter()
                    try:
                        candidate.prepare(
                            f"INSERT INTO ? USING {family} "
                            f"TAGS ({tags}) VALUES ({placeholders})"
                        )
                    finally:
                        stages["prepare"] = time.perf_counter() - prepare_started
                except BaseException:
                    candidate.close()
                    raise
                try:
                    with self._lock:
                        cached = self._wide_statements[connection_id]
                        if len(cached) >= 32:
                            _expired_family, expired_statement = cached.popitem(last=False)
                            expired_statement.close()
                        cached[family] = candidate
                except BaseException:
                    candidate.close()
                    raise
                statement = candidate
            # 绑定不写库。仅在首次执行前置位；后续分片失败不得重置整批的不确定状态。
            write_wide_stmt2(
                connection,
                driver,
                schema=schema,
                records=records,
                device_types=device_types,
                statement=statement,
                before_execute=lambda: lease.begin_write(write_started),
                stage_seconds=stages,
            )
            self._observe_wide_write(
                rows=len(records),
                devices=len(device_types),
                stages=stages,
            )

    async def verify_existing_wide_table(
        self,
        schema: WideSchema,
        *,
        wind_farm_id: str,
        device_id: str,
        device_type: str,
    ) -> None:
        """Rebuild safe read cache only from persisted ownership and live schema."""
        name = f"{schema.database_name(wind_farm_id)}." f"{schema.subtable_name(device_id)}"
        with self._lock:
            if name in self._wide_unknown_tables:
                raise TDengineSchemaConflictError("wide table has unresolved writes")
            if name in self._verified_tables:
                return
        await self._run_bounded(
            self._verify_existing_wide_table_sync,
            schema=schema,
            wind_farm_id=wind_farm_id,
            device_id=device_id,
            device_type=device_type,
        )

    def _verify_existing_wide_table_sync(
        self,
        *,
        schema: WideSchema,
        wind_farm_id: str,
        device_id: str,
        device_type: str,
        lease: _OperationLease,
    ) -> None:
        database = schema.database_name(wind_farm_id)
        stable = schema.supertable_name()
        table = schema.subtable_name(device_id)
        full_name = f"{database}.{table}"
        description = self._identity_json(
            (
                wind_farm_id,
                device_id,
                schema.point_table_id,
                schema.data_level.value,
                schema.fingerprint,
            )
        )
        digest = hashlib.sha256(description.encode("utf-8")).hexdigest()
        try:
            self._metadata.require_ready_wide_table(
                name=full_name,
                fingerprint=schema.fingerprint,
                identity_sha256=digest,
            )
        except WideTableNotCreatedError:
            # Missing registry is not sufficient evidence of a missing physical
            # table. A foreign table with the same name must fail closed.
            with self._borrow_connection(lease=lease) as (connection, _driver):
                lease.remaining()
                observed = list(
                    connection.query(
                        "SELECT table_name FROM information_schema.ins_tables "
                        f"WHERE db_name = '{database}' AND table_name = '{table}'"
                    )
                )
            if observed:
                raise TDengineSchemaConflictError(
                    "unregistered physical wide table already exists"
                ) from None
            raise
        except MetadataConflictError as exc:
            raise TDengineSchemaConflictError(
                "historical wide table ownership cannot be proven"
            ) from exc
        names = StorageObjectNames(
            database=database,
            stable=stable,
            table=table,
            database_identity_sha256="",
            stable_identity_sha256="",
            table_identity_sha256=digest,
        )
        with self._ddl_lock, self._borrow_connection(lease=lease) as (connection, _):
            lease.remaining()
            self._verify_wide_table(
                connection,
                names=names,
                schema=schema,
                device_id=device_id,
                device_type=device_type,
            )
            with self._lock:
                if full_name in self._wide_unknown_tables:
                    raise TDengineSchemaConflictError("wide table became uncertain")
                self._verified_tables.add(full_name)
                self._wide_device_types[full_name] = device_type

    async def run_trace(self, operation: Callable[..., _Result], *args: Any) -> _Result:
        """Run control evidence operations under the shared pool deadline."""

        def execute(*, lease: _OperationLease) -> _Result:
            with self._borrow_connection(lease=lease) as (connection, _driver):
                return operation(connection, lease, *args)

        return await self._run_bounded(execute)

    async def fetch_wide_history(
        self,
        schema: WideSchema,
        query: WideHistoryFilter,
    ) -> tuple[WideHistoryRow, ...]:
        """Fetch exact physical fields without merging versions or filling gaps."""
        query.validate(schema, maximum=self._config.query.max_page_size + 1)
        return await self._run_bounded(self._fetch_wide_history_sync, schema=schema, query=query)

    def _fetch_wide_history_sync(
        self,
        *,
        schema: WideSchema,
        query: WideHistoryFilter,
        lease: _OperationLease,
    ) -> tuple[WideHistoryRow, ...]:
        name = (
            f"{schema.database_name(query.wind_farm_id)}."
            f"{schema.subtable_name(query.device_id)}"
        )
        with self._lock:
            if name not in self._verified_tables or name in self._wide_unknown_tables:
                raise TDengineSchemaConflictError(
                    "historical wide table is unverified or has unresolved writes"
                )
        by_id = {column.point_id: column for column in schema.columns}
        projected = tuple(by_id[point_id] for point_id in query.point_ids)
        column_sql = ", ".join(column.column_name for column in projected)
        filters = [
            f"ts >= {query.start_time_us}",
            f"ts < {query.end_time_us}",
        ]
        if query.after_time_us is not None:
            filters.append(f"ts > {query.after_time_us}")
        # 限制每次原生查询的结果集。物理子表的微秒主键唯一，续页不使用 OFFSET。
        budget = max(1, min(256, 1048576 // schema.declared_row_bytes))
        indexes = {column.point_id: index for index, column in enumerate(schema.columns)}
        records: list[Any] = []
        with self._borrow_connection(lease=lease) as (connection, _driver):
            while len(records) < query.limit:
                lease.remaining()
                limit = min(budget, query.limit - len(records))
                extra = f" AND ts > {self._datetime_us(records[-1][0])}" if records else ""
                sql = (
                    f"SELECT ts, {column_sql}, quality FROM {name} "
                    f"WHERE {' AND '.join(filters)}{extra} ORDER BY ts ASC LIMIT {limit}"
                )
                page = list(connection.query(sql))
                if len(page) > limit or (
                    page
                    and records
                    and self._datetime_us(page[0][0]) <= self._datetime_us(records[-1][0])
                ):
                    raise TDengineSchemaConflictError("历史查询分页边界无效")
                records.extend(page)
                if len(page) < limit:
                    break
        result: list[WideHistoryRow] = []
        for raw in records:
            if len(raw) != len(projected) + 2:
                raise TDengineSchemaConflictError("wide query returned unexpected row width")
            timestamp = self._datetime_us(raw[0])
            bits = raw[-1]
            if not isinstance(bits, bytes | bytearray | memoryview):
                raise TDengineSchemaConflictError("wide quality bitmap is not binary")
            try:
                qualities = unpack_quality_bitmap(bytes(bits), len(schema.columns))
            except ValueError as exc:
                raise TDengineSchemaConflictError("corrupt wide quality bitmap") from exc
            fields = tuple(
                (column.point_id, raw[i + 1], qualities[indexes[column.point_id]])
                for i, column in enumerate(projected)
            )
            result.append(WideHistoryRow(timestamp, fields))
        return tuple(result)

    @staticmethod
    def _datetime_us(value: object) -> int:
        from datetime import UTC, datetime

        if isinstance(value, int):
            return value
        if isinstance(value, str):
            with suppress(ValueError):
                return int(value)
            try:
                normalized = value.replace(" +", "+").replace(" -", "-").replace(" Z", "Z")
                value = datetime.fromisoformat(normalized)
            except ValueError as exc:
                raise TDengineSchemaConflictError(
                    f"TDengine returned an invalid timestamp string: {value!r}"
                ) from exc
        if isinstance(value, datetime):
            if value.tzinfo is None:
                raise TDengineSchemaConflictError("TDengine returned a timezone-naive timestamp")
            moment = value.astimezone(UTC)
            epoch = datetime(1970, 1, 1, tzinfo=UTC)
            delta = moment - epoch
            return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds
        raise TDengineSchemaConflictError("TDengine returned an invalid timestamp representation")
