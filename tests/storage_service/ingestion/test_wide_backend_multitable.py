"""Production TDengine multi-device STMT2 connection reuse and UNKNOWN fencing."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, cast
from unittest.mock import Mock

import pytest

from core.domain.kafka_wire import WideDataLevel
from storage_service.application.ingestion_contract import (
    WriteNotStartedError,
    WriteUnconfirmedError,
)
from storage_service.domain.wide_record import WideRecord
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.adapters.outbound.tdengine_backend import (
    TDengineBackend,
    _OperationLease,
)
from tests.storage_service.config_factory import build_storage_config
from tests.support.kafka_wire import build_record, encode_record, fixture_row, point_entry

pytestmark = pytest.mark.module


_SCHEMA_POINT_TABLE_ID = "pt_" + "3d" * 32


def _schema() -> WideSchema:
    return WideSchema.build(
        point_table_id=_SCHEMA_POINT_TABLE_ID,
        data_level=WideDataLevel.PROTOCOL,
        points=(PhysicalPoint("power", "INT"), PhysicalPoint("speed", "FLOAT")),
        max_row_bytes=65536,
    )


def _record(schema: WideSchema, device: str, second: int) -> WideRecord:
    payload = build_record(
        [
            point_entry("power", 5),
            point_entry("speed", 1.5),
        ],
        batch_id=f"batch-multitable-{device}-{second:02d}",
        wind_farm_id="farm",
        device_config_id="device.0.0",
        device_id=device,
        data_level="protocol",
        sample_time=f"2026-11-25T12:00:{second:02d}Z",
        publish_time=f"2026-11-25T12:00:{second:02d}Z",
    )
    return fixture_row(
        encode_record(payload),
        payload,
        physical_points=tuple(column.point_id for column in schema.columns),
    )


async def _setup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[TDengineBackend, MetadataStore, Mock, Mock]:
    config = build_storage_config()
    engine = config.tdengine.model_copy(update={"max_connections": 1, "max_inflight_sql": 1})
    config = config.model_copy(update={"tdengine": engine})
    metadata = MetadataStore(tmp_path / "metadata.sqlite3")
    metadata.open()
    driver, connection, statement = Mock(), Mock(), Mock()
    connection.query.return_value = []
    connection.stmt2_statement.return_value = statement
    statement.execute.return_value = 2
    driver.connect.return_value = connection
    driver.stmt2_bind_param_view.side_effect = lambda **kwargs: kwargs
    monkeypatch.setenv("WIND_HUB_TDENGINE_USER", "root")
    monkeypatch.setenv("WIND_HUB_TDENGINE_PASSWORD", "taosdata")
    monkeypatch.setattr(
        "storage_service.infrastructure.adapters.outbound.tdengine_backend.import_module",
        lambda _: cast(Any, driver),
    )
    backend = TDengineBackend(config=config, metadata=metadata)
    await backend.open()
    schema = _schema()
    database = schema.database_name("farm")
    for device in ("wtg001", "wtg002"):
        name = f"{database}.{schema.subtable_name(device)}"
        backend._verified_tables.add(name)
        backend._wide_device_types[name] = "wind"
    return backend, metadata, connection, statement


@pytest.mark.asyncio
async def test_multi_device_statement_prepared_once_per_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend, metadata, connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()
    try:
        await backend.insert_wide_batch(
            schema, [_record(schema, "wtg001", 0), _record(schema, "wtg002", 0)]
        )
        await backend.insert_wide_batch(
            schema, [_record(schema, "wtg001", 1), _record(schema, "wtg002", 1)]
        )
        statement.prepare.assert_called_once()
        assert statement.bind.call_count == 2
        assert len(statement.bind.call_args.args[0]) == 2
        assert statement.execute.call_count == 2
        connection.execute.assert_called_once_with(f"USE {schema.database_name('farm')}")
    finally:
        await backend.close()
        metadata.close()
    statement.close.assert_called_once()
    connection.close.assert_called_once()


@pytest.mark.asyncio
async def test_unknown_multidevice_write_fences_every_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend, metadata, connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()
    replacement = Mock()
    replacement.query.return_value = []
    assert backend._driver is not None
    monkeypatch.setattr(backend._driver, "connect", Mock(return_value=replacement))
    statement.execute.side_effect = OSError("injected partial-success uncertainty")
    try:
        with pytest.raises(OSError, match="uncertainty"):
            await backend.insert_wide_batch(
                schema, [_record(schema, "wtg001", 0), _record(schema, "wtg002", 0)]
            )
        database = schema.database_name("farm")
        assert backend._wide_unknown_tables == {
            f"{database}.{schema.subtable_name(device)}" for device in ("wtg001", "wtg002")
        }
        # UNKNOWN 表围栏不是永久 Schema 冲突：以可重试的未确认错误拒绝写入，
        # 物理表围栏保留至可信收敛（§8.2.8）。
        with pytest.raises(WriteUnconfirmedError, match="UNKNOWN"):
            await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 1)])
    finally:
        await backend.close()
        metadata.close()
    statement.close.assert_called_once()
    connection.close.assert_called_once()


@pytest.mark.asyncio
async def test_prestart_failure_is_retryable_and_keeps_tables_unfenced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """可证明未进入 STMT2 的失败（write_started 未置位且线程已终结）→ 可重试。"""
    backend, metadata, _connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()
    statement.prepare.side_effect = OSError("prepare failed before any write")
    try:
        with pytest.raises(WriteNotStartedError, match="not started"):
            await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 0)])
        assert backend._wide_unknown_tables == set()
    finally:
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
async def test_timeout_without_start_event_still_fences_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """事件未置位不等于没有写入：超时（原生线程可能仍在执行）一律保留围栏。"""
    backend, metadata, _connection, _statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()

    async def timed_out(_operation: object, **_kwargs: object) -> None:
        raise TimeoutError("native thread still running")

    monkeypatch.setattr(backend, "_run_bounded", timed_out)
    try:
        with pytest.raises(TimeoutError):
            await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 0)])
        database = schema.database_name("farm")
        assert backend._wide_unknown_tables == {f"{database}.{schema.subtable_name('wtg001')}"}
    finally:
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
async def test_cancellation_always_fences_even_without_start_event(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend, metadata, _connection, _statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()

    async def cancelled(_operation: object, **_kwargs: object) -> None:
        raise asyncio.CancelledError

    monkeypatch.setattr(backend, "_run_bounded", cancelled)
    try:
        with pytest.raises(asyncio.CancelledError):
            await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 0)])
        database = schema.database_name("farm")
        assert backend._wide_unknown_tables == {f"{database}.{schema.subtable_name('wtg001')}"}
    finally:
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
async def test_valueerror_prestart_stays_conservatively_fenced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ValueError 不入"安全重试"通道：即便预写失败也保守保留围栏（§8.1 分类）。"""
    backend, metadata, _connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()
    statement.prepare.side_effect = ValueError("bad bind")
    try:
        with pytest.raises(ValueError, match="bad bind"):
            await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 0)])
        database = schema.database_name("farm")
        assert backend._wide_unknown_tables == {f"{database}.{schema.subtable_name('wtg001')}"}
    finally:
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
async def test_stmt2_stage_summary_is_bounded_to_256_writes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    backend, metadata, _connection, _statement = await _setup(tmp_path, monkeypatch)
    try:
        with caplog.at_level("INFO"):
            for _ in range(256):
                backend._observe_wide_write(
                    rows=10,
                    devices=2,
                    stages={"prepare": 0.0, "columns": 0.002, "bind": 0.003, "execute": 0.004},
                )
        assert backend._wide_stage_calls == 0
        assert backend._wide_stage_rows == 0
        assert "rows=2560 devices=512" in caplog.text
        assert "columns_mean_ms=2.000" in caplog.text
        assert "bind_mean_ms=3.000" in caplog.text
        assert "execute_mean_ms=4.000" in caplog.text
    finally:
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
async def test_stale_binding_discards_session_before_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend, metadata, connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()
    try:
        await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 0)])
        statement.bind.side_effect = RuntimeError("stmt2 prepare is not called")
        with pytest.raises(WriteNotStartedError):
            await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 1)])
        assert not backend._wide_unknown_tables
        statement.execute.assert_called_once()
        statement.close.assert_called_once()
        connection.close.assert_called_once()
        assert not backend._wide_statements
    finally:
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
async def test_expired_native_bind_cannot_enter_execute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading

    backend, metadata, connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()
    release = threading.Event()
    entered = threading.Event()

    def block(*args: object) -> None:
        entered.set()
        assert release.wait(3)

    statement.bind.side_effect = block
    monkeypatch.setattr(
        "storage_service.infrastructure.adapters.outbound.tdengine_backend._OperationLease",
        lambda _: _OperationLease(100),
    )
    try:
        with pytest.raises(WriteNotStartedError):
            await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 0)])
        assert entered.is_set() and not backend._wide_unknown_tables
        release.set()
        for _ in range(100):
            if connection.close.called:
                break
            await asyncio.sleep(0.01)
        assert connection.close.called
        statement.execute.assert_not_called()
    finally:
        release.set()
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
async def test_late_execute_success_settles_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import time

    backend, metadata, connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()

    def execute() -> int:
        time.sleep(0.15)
        return 1

    statement.execute.side_effect = execute
    monkeypatch.setattr(
        "storage_service.infrastructure.adapters.outbound.tdengine_backend._OperationLease",
        lambda _: _OperationLease(100),
    )
    try:
        await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 0)])
        statement.execute.assert_called_once()
        connection.close.assert_called_once()
        assert not backend._wide_unknown_tables
    finally:
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
async def test_private_driver_exception_after_execute_is_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class NativeError(Exception):
        pass

    backend, metadata, connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()
    statement.execute.side_effect = NativeError()
    try:
        with pytest.raises(WriteUnconfirmedError, match="NativeError") as failure:
            await backend.insert_wide_batch(schema, [_record(schema, "wtg001", 0)])
        assert isinstance(failure.value.__cause__, NativeError)
        assert backend._wide_unknown_tables
        connection.close.assert_called_once()
        statement.execute.assert_called_once()
    finally:
        await backend.close()
        metadata.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case", ["complete", "missing", "quality", "value", "duplicate", "identity", "offline"]
)
async def test_lost_execute_receipt_requires_complete_readback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    backend, metadata, connection, statement = await _setup(tmp_path, monkeypatch)
    schema = _schema()
    records = [_record(schema, "wtg001", i) for i in (0, 1)]
    statement.execute.side_effect = OSError("lost reply")
    rows = [(r.sample_time_us, 5, 1.5, r.quality_bitmap) for r in records]
    if case == "quality":
        rows[1] = (*rows[1][:-1], b"wrong")
    if case == "value":
        rows[1] = (rows[1][0], 6, *rows[1][2:])
    if case == "duplicate":
        rows[1] = rows[0]
    rows = [(*r, "wtg001", "wind", schema.point_table_id, 2, schema.fingerprint) for r in rows]
    if case == "identity":
        rows[1] = (*rows[1][:-1], "foreign")
    connection.query.return_value = rows[:1] if case == "missing" else rows
    if case == "offline":
        connection.query.side_effect = [ConnectionError("restarting"), rows]
    try:
        if case in {"complete", "offline"}:
            await backend.insert_wide_batch(schema, records)
            assert not backend._wide_unknown_tables
        else:
            with pytest.raises(OSError, match="lost reply"):
                await backend.insert_wide_batch(schema, records)
            assert backend._wide_unknown_tables
        statement.execute.assert_called_once()
        assert connection.query.call_count == (2 if case == "offline" else 1)
    finally:
        await backend.close()
        metadata.close()
