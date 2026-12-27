"""真实 TDengine 宽表缺表、登记冲突与 replay 可见性集成测试。"""

from __future__ import annotations

import sqlite3
import time
import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from contracts import configuration_pb2 as configuration_pb
from core.configuration.semantic_archive import SemanticBinding
from core.configuration.semantic_identity import device_config_identity, point_table_identity
from core.domain.kafka_wire import WideDataLevel, WideIdentity
from storage_service.application.config import StorageConfig
from storage_service.application.wide_aggregate import WideAggregationService
from storage_service.application.wide_group_query import (
    GroupedWideRows,
    GroupedWideSelector,
    WideGroupedHistoryService,
)
from storage_service.application.wide_query import (
    WideCursorCodec,
    WideHistoryFilter,
    WideHistoryQueryService,
)
from storage_service.domain.errors import HistoryReplayUnavailableError, TDengineSchemaConflictError
from storage_service.domain.quality_bitmap import PointQuality, pack_quality_bitmap
from storage_service.domain.wide_record import WideRecord
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.adapters.outbound.tdengine_backend import TDengineBackend
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver
from tests.fixtures.services.r5_stack import (
    R5Stack,
    docker_available,
    down_stack,
    up_stack,
)
from tests.storage_service.config_factory import build_storage_config

DEVICE_TYPE = "wind_turbine"
POINT_ID = "active_power"
pytestmark = [pytest.mark.module, pytest.mark.real_service, pytest.mark.docker]


@dataclass
class RealWideEnvironment:
    stack: R5Stack
    config: StorageConfig
    metadata: MetadataStore
    backend: TDengineBackend
    history: WideHistoryQueryService
    schema: WideSchema
    point_table: configuration_pb.RuntimePointTable
    farm: str
    metadata_path: Path
    start_us: int
    end_us: int

    @property
    def database(self) -> str:
        return self.schema.database_name(self.farm)

    def physical_name(self, device_id: str) -> str:
        return f"{self.database}.{self.schema.subtable_name(device_id)}"


@pytest.fixture(scope="module")
def stack() -> Iterator[R5Stack]:
    assert docker_available(), "BLOCKED: 真实宽表集成测试要求 Docker daemon"
    value = up_stack()
    try:
        version = value.tdengine_sql("SELECT SERVER_VERSION()")
        assert version["data"][0][0] == "3.3.6.13"
        yield value
    finally:
        down_stack(value)


@pytest.fixture
async def real_wide(
    stack: R5Stack, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[RealWideEnvironment, None]:
    suffix = uuid.uuid4().hex
    farm = f"d5-missing-{suffix}"
    point_table = configuration_pb.RuntimePointTable(
        table_name=f"d5_missing_{suffix}",
        protocol="modbus",
    )
    point_table.points.add(
        point_name=POINT_ID,
        protocol=point_table.protocol,
        raw_dtype="float64",
        dtype="float64",
    )
    table_id = point_table_identity(point_table)
    schema = WideSchema.build(
        point_table_id=table_id,
        data_level=WideDataLevel.PROTOCOL,
        points=(PhysicalPoint(POINT_ID, "DOUBLE"),),
        max_row_bytes=65536,
    )
    base = build_storage_config()
    tdengine = base.tdengine.model_copy(
        update={
            "endpoint": stack.tdengine_rest,
            "max_connections": 2,
            "max_inflight_sql": 2,
        }
    )
    config = base.model_copy(update={"tdengine": tdengine, "allowed_wind_farms": [farm]})
    monkeypatch.setenv("WIND_HUB_TDENGINE_USER", "root")
    monkeypatch.setenv("WIND_HUB_TDENGINE_PASSWORD", "taosdata")
    metadata_path = tmp_path / "metadata.sqlite3"
    metadata = MetadataStore(metadata_path)
    metadata.open()
    device = configuration_pb.RuntimeDevice(
        device_id="wtg-fixture",
        farm_id=farm,
        protocol=point_table.protocol,
        point_table_name=point_table.table_name,
        device_type=DEVICE_TYPE,
    )
    # 同一 PointTable 的全部历史设备均须保留磁盘归档，避免仅登记元数据。
    CurrentStorageResolver(tmp_path / "bindings", metadata).pin_current(
        (device,), (point_table,), frozenset({farm})
    )
    backend = TDengineBackend(config=config, metadata=metadata)
    now_us = time.time_ns() // 1000
    environment = RealWideEnvironment(
        stack=stack,
        config=config,
        metadata=metadata,
        backend=backend,
        history=WideHistoryQueryService(
            backend=backend,
            codec=WideCursorCodec(b"d5-missing-wide-table-secret-32bytes"),
        ),
        schema=schema,
        point_table=point_table,
        farm=farm,
        metadata_path=metadata_path,
        start_us=now_us - 1_000_000,
        end_us=now_us + 10_000_000,
    )
    await backend.open()
    try:
        yield environment
    finally:
        try:
            await backend.close()
        finally:
            try:
                metadata.close()
            finally:
                stack.tdengine_sql(f"DROP DATABASE IF EXISTS {environment.database}")


def _semantic_device_config_id(environment: RealWideEnvironment, device_id: str) -> str:
    device = configuration_pb.RuntimeDevice(
        device_id=device_id,
        farm_id=environment.farm,
        protocol=environment.point_table.protocol,
        point_table_name=environment.point_table.table_name,
        device_type=DEVICE_TYPE,
    )
    binding = SemanticBinding(
        device=device,
        point_table=environment.point_table,
        device_config_id=device_config_identity(device, environment.point_table),
        point_table_id=environment.schema.point_table_id,
    )
    environment.metadata.register_semantic_binding(binding)
    return binding.device_config_id


def _filter(
    environment: RealWideEnvironment, device_id: str, *, quality: bool
) -> WideHistoryFilter:
    return WideHistoryFilter(
        wind_farm_id=environment.farm,
        device_id=device_id,
        device_config_id=_semantic_device_config_id(environment, device_id),
        data_level=WideDataLevel.PROTOCOL,
        start_time_us=environment.start_us,
        end_time_us=environment.end_us,
        point_ids=(POINT_ID,),
        limit=10,
        qualities=(int(PointQuality.GOOD),) if quality else (),
    )


async def _create_table(environment: RealWideEnvironment, device_id: str) -> None:
    await environment.backend.ensure_wide_table(
        environment.schema,
        wind_farm_id=environment.farm,
        device_id=device_id,
        device_type=DEVICE_TYPE,
    )


def _force_cold_verification(environment: RealWideEnvironment, device_id: str) -> None:
    # 直接篡改持久登记或 TAG 后，清除该目标的进程内验证缓存以模拟冷启动读取。
    environment.backend._verified_tables.discard(environment.physical_name(device_id))


async def _assert_conflict(environment: RealWideEnvironment, device_id: str, quality: bool) -> None:
    with pytest.raises(TDengineSchemaConflictError):
        await environment.history.query(
            schema=environment.schema,
            filter_=_filter(environment, device_id, quality=quality),
            device_type=DEVICE_TYPE,
        )


@pytest.mark.parametrize("quality", [False, True], ids=["plain", "quality"])
async def test_registered_device_without_subtable_returns_empty(
    real_wide: RealWideEnvironment, quality: bool
) -> None:
    page = await real_wide.history.query(
        schema=real_wide.schema,
        filter_=_filter(real_wide, "wtg-never-created", quality=quality),
        device_type=DEVICE_TYPE,
    )
    assert page.complete
    assert page.rows == ()
    assert page.next_page_token == ""


class _TwoDeviceResolver:
    def __init__(self, environment: RealWideEnvironment, device_ids: tuple[str, ...]) -> None:
        self._environment = environment
        self._device_ids = device_ids

    def list_wide_identities(
        self,
        *,
        wind_farm_id: str,
        device_ids: tuple[str, ...],
        point_table_id: str,
        device_type: str,
        data_level: WideDataLevel,
    ) -> tuple[WideIdentity, ...]:
        assert wind_farm_id == self._environment.farm
        assert device_ids == self._device_ids
        assert point_table_id == self._environment.schema.point_table_id
        assert device_type == DEVICE_TYPE
        assert data_level == WideDataLevel.PROTOCOL
        return tuple(
            WideIdentity(
                wind_farm_id,
                _semantic_device_config_id(self._environment, device),
                device,
                data_level,
            )
            for device in device_ids
        )

    async def resolve_wide_schema(
        self, record: WideIdentity, *, type_mapping: object, max_row_bytes: int
    ) -> WideSchema:
        assert record.device_id in self._device_ids
        assert type_mapping == self._environment.config.tdengine.type_mapping
        assert max_row_bytes == 65536
        return self._environment.schema

    def wide_device_type(self, identity: WideIdentity) -> str:
        assert identity.device_id in self._device_ids
        return DEVICE_TYPE


@pytest.mark.parametrize("quality", [False, True], ids=["plain", "quality"])
async def test_grouped_query_skips_missing_device_and_returns_only_real_rows(
    real_wide: RealWideEnvironment, quality: bool
) -> None:
    created = "wtg-created"
    missing = "wtg-missing"
    devices = (created, missing)
    await _create_table(real_wide, created)
    timestamps = (real_wide.start_us + 100_000, real_wide.start_us + 200_000)
    await real_wide.backend.insert_wide_batch(
        real_wide.schema,
        [
            WideRecord(
                wind_farm_id=real_wide.farm,
                device_config_id=_semantic_device_config_id(real_wide, created),
                device_id=created,
                data_level=WideDataLevel.PROTOCOL,
                sample_time_us=timestamp,
                point_ids=(POINT_ID,),
                values=(100.5 + index,),
                quality_bitmap=pack_quality_bitmap([int(PointQuality.GOOD)]),
            )
            for index, timestamp in enumerate(timestamps)
        ],
    )
    grouped = WideGroupedHistoryService(
        history=real_wide.history,
        aggregation=WideAggregationService(history=real_wide.history, secret=b"g" * 32),
        resolver=_TwoDeviceResolver(real_wide, devices),
        type_mapping=real_wide.config.tdengine.type_mapping,
        cursor_secret=b"c" * 32,
    )
    selector = GroupedWideSelector(
        wind_farm_id=real_wide.farm,
        device_ids=devices,
        device_type=DEVICE_TYPE,
        point_table_id=real_wide.schema.point_table_id,
        data_level=WideDataLevel.PROTOCOL,
        point_ids=(POINT_ID,),
        qualities=(int(PointQuality.GOOD),) if quality else (),
        start_time_us=real_wide.start_us,
        end_time_us=real_wide.end_us,
    )
    groups: list[GroupedWideRows] = []
    token = ""
    for _ in range(4):
        page = await grouped.query(selector=selector, page_size=10, page_token=token)
        groups.extend(page.groups)
        token = page.next_page_token
        if page.complete:
            break
    else:
        pytest.fail("分组宽表查询未在有界页数内完成")
    assert token == ""
    assert len(groups) == 1
    assert groups[0].identity.device_id == created
    assert [row.sample_time_us for row in groups[0].rows] == list(timestamps)
    assert [row.points[0][1] for row in groups[0].rows] == [100.5, 101.5]
    assert all(row.points[0][2] == PointQuality.GOOD for row in groups[0].rows)


@pytest.mark.parametrize("quality", [False, True], ids=["plain", "quality"])
async def test_physical_table_without_registration_is_schema_conflict(
    real_wide: RealWideEnvironment, quality: bool
) -> None:
    device = "wtg-unregistered"
    await _create_table(real_wide, device)
    with sqlite3.connect(real_wide.metadata_path) as connection:
        connection.execute(
            "DELETE FROM storage_objects WHERE name = ?",
            (real_wide.physical_name(device),),
        )
    _force_cold_verification(real_wide, device)
    await _assert_conflict(real_wide, device, quality)


@pytest.mark.parametrize("quality", [False, True], ids=["plain", "quality"])
async def test_creating_registration_is_schema_conflict(
    real_wide: RealWideEnvironment, quality: bool
) -> None:
    device = "wtg-creating"
    await _create_table(real_wide, device)
    with sqlite3.connect(real_wide.metadata_path) as connection:
        connection.execute(
            "UPDATE storage_objects SET state = 'CREATING' WHERE name = ?",
            (real_wide.physical_name(device),),
        )
    _force_cold_verification(real_wide, device)
    await _assert_conflict(real_wide, device, quality)


@pytest.mark.parametrize("quality", [False, True], ids=["plain", "quality"])
async def test_registered_schema_fingerprint_mismatch_is_schema_conflict(
    real_wide: RealWideEnvironment, quality: bool
) -> None:
    device = "wtg-wrong-registration"
    await _create_table(real_wide, device)
    with sqlite3.connect(real_wide.metadata_path) as connection:
        connection.execute(
            "UPDATE storage_objects SET schema_fingerprint = ? WHERE name = ?",
            ("0" * 64, real_wide.physical_name(device)),
        )
    _force_cold_verification(real_wide, device)
    await _assert_conflict(real_wide, device, quality)


@pytest.mark.parametrize("quality", [False, True], ids=["plain", "quality"])
async def test_actual_schema_fingerprint_tag_mismatch_is_schema_conflict(
    real_wide: RealWideEnvironment, quality: bool
) -> None:
    device = "wtg-wrong-tag"
    await _create_table(real_wide, device)
    real_wide.stack.tdengine_sql(
        f"ALTER TABLE {real_wide.physical_name(device)} " f"SET TAG schema_fingerprint='{'0' * 64}'"
    )
    _force_cold_verification(real_wide, device)
    await _assert_conflict(real_wide, device, quality)


@pytest.mark.parametrize("quality", [False, True], ids=["plain", "quality"])
async def test_replay_unavailable_rejects_absent_table_for_plain_and_quality(
    real_wide: RealWideEnvironment, quality: bool
) -> None:
    history = WideHistoryQueryService(
        backend=real_wide.backend,
        codec=WideCursorCodec(b"r" * 32),
        read_available=lambda: False,
    )
    with pytest.raises(HistoryReplayUnavailableError, match="replay"):
        await history.query(
            schema=real_wide.schema,
            filter_=_filter(real_wide, "wtg-absent-during-replay", quality=quality),
            device_type=DEVICE_TYPE,
        )


async def test_sql_rpc_export_repin_and_latency_distribution(
    real_wide: RealWideEnvironment,
    tmp_path: Path,
    monkeypatch,
    record_property,
) -> None:
    """独立 SQL、回环 gRPC、归档文件逐行对账，翻页期间追加语义版本。"""
    import asyncio
    import hashlib
    import json
    import math
    from dataclasses import replace
    from types import SimpleNamespace
    from unittest.mock import Mock

    import grpc
    import taosws

    from contracts import storage_service_pb2 as pb
    from contracts import storage_service_pb2_grpc as rpc
    from core.infrastructure.runtime_config import CurrentRuntimeConfig, RuntimeBootstrap
    from storage_service import main as storage_main
    from storage_service.application.config import AuthConfig, CallerPermission
    from storage_service.application.metrics import StorageRuntimeMetrics
    from storage_service.application.runtime_config import CurrentStoragePlan
    from storage_service.application.tasks import AsyncStorageTasks
    from storage_service.domain.quality_bitmap import unpack_quality_bitmap
    from storage_service.infrastructure.adapters.inbound.grpc_server import StorageServicer

    env = real_wide
    device = configuration_pb.RuntimeDevice(
        device_id="wtg-readback",
        farm_id=env.farm,
        protocol=env.point_table.protocol,
        point_table_name=env.point_table.table_name,
        device_type=DEVICE_TYPE,
        enabled=True,
    )
    device_id = device.device_id
    config_id = device_config_identity(device, env.point_table)
    resolver = CurrentStorageResolver(tmp_path / "bindings", env.metadata)
    farms = frozenset({env.farm})
    resolver.pin_current((device,), (env.point_table,), farms)
    await _create_table(env, device_id)
    base = (env.start_us // 1_000_000) * 1_000_000
    delta = 2.0**-20
    expected = [(base + i * 1000, i / 8.0 + delta) for i in range(33)]
    await env.backend.insert_wide_batch(
        env.schema,
        [
            WideRecord(
                wind_farm_id=env.farm,
                device_config_id=config_id,
                device_id=device_id,
                data_level=WideDataLevel.PROTOCOL,
                sample_time_us=stamp,
                point_ids=(POINT_ID,),
                values=(value,),
                quality_bitmap=pack_quality_bitmap([int(PointQuality.GOOD)]),
            )
            for stamp, value in expected
        ],
    )
    column = env.schema.columns[0].column_name
    table = env.physical_name(device_id)
    host, port = env.stack.tdengine_rest.rsplit(":", 1)
    connection = taosws.connect(
        user="root",
        password="taosdata",
        host=host,
        port=int(port),
        read_timeout="10s",
    )
    try:
        rows = connection.query(f"SELECT CAST(ts AS BIGINT), {column} FROM {table} ORDER BY ts")
        assert [(int(stamp), float(value)) for stamp, value in rows] == expected
        (reference,) = list(
            connection.query(
                f"SELECT COUNT(*), MIN({column}), MAX({column}), AVG({column}) FROM {table}"
            )
        )
        assert list(map(float, reference)) == [33, delta, 4 + delta, 2 + delta]
    finally:
        connection.close()
    root = tmp_path / "exports"
    root.mkdir(mode=0o700)
    token = uuid.uuid4().hex + uuid.uuid4().hex
    monkeypatch.setenv("WIND_HUB_TEST_STORAGE_READER", token)
    caller = CallerPermission(
        token_env="WIND_HUB_TEST_STORAGE_READER",
        permissions=["storage.read", "storage.export"],
        wind_farms=[env.farm],
    )
    config = env.config.model_copy(
        update={
            "auth": AuthConfig(callers=[caller]),
            "export": env.config.export.model_copy(update={"root": root}),
        }
    )
    for _, _, identity, table_id in env.metadata.list_device_bindings():
        assert resolver.archive.load(identity, table_id).point_table == env.point_table

    def source(digest, table):
        dto = configuration_pb.ServiceRuntimeConfigResponse(
            service_id="storage",
            service_type=configuration_pb.SERVICE_STORAGE,
            config_hash=digest,
        )
        dto.storage.devices.add().CopyFrom(device)
        dto.storage.point_tables.add().CopyFrom(table)
        return CurrentRuntimeConfig(config_hash=digest, config=dto)

    initial = source("a" * 64, env.point_table)
    revised = configuration_pb.RuntimePointTable()
    revised.CopyFrom(env.point_table)
    revised.points[0].business_point_name = "new_power"
    rotated = source("b" * 64, revised)
    candidate = source("c" * 64, revised)
    queue = iter((candidate, rotated, rotated))
    plan = CurrentStoragePlan(
        service_id="storage",
        config_hash=initial.config_hash,
        bind_address="127.0.0.1:50090",
        farms=(env.farm,),
        kafka_servers=(env.stack.kafka,),
        kafka_topic="samples",
        kafka_group="readback",
        tdengine_endpoint=env.stack.tdengine_rest,
        settings={},
    )

    async def fetch(bootstrap, service_type):
        assert (
            bootstrap.service_id == "storage" and service_type == configuration_pb.SERVICE_STORAGE
        )
        return next(queue)

    def decode(item):
        endpoint = "127.0.0.1:1" if item is candidate else plan.tdengine_endpoint
        decoded = replace(plan, config_hash=item.config_hash, tdengine_endpoint=endpoint)
        return config, decoded, tmp_path

    monkeypatch.setattr(storage_main, "get_runtime_config", fetch)
    monkeypatch.setattr(storage_main, "current_storage_config", decode)
    manager = storage_main._reload_manager(
        RuntimeBootstrap("storage", "configuration:50051"),
        initial,
        config,
        plan,
        tmp_path,
        resolver,
    )
    aggregation = WideAggregationService(history=env.history, secret=b"a" * 32)
    grouped = WideGroupedHistoryService(
        history=env.history,
        aggregation=aggregation,
        resolver=resolver,
        type_mapping=config.tdengine.type_mapping,
        cursor_secret=b"c" * 32,
    )
    jobs = AsyncStorageTasks(
        config=config, metadata=env.metadata, grouped_history=grouped, backup=Mock()
    )
    service = StorageServicer(
        backend=env.backend,
        config=config,
        metadata=env.metadata,
        wide_query=env.history,
        wide_aggregation=aggregation,
        grouped_query=grouped,
        jobs=jobs,
        point_tables=resolver,
        consumer=SimpleNamespace(recovering=False),
        cursor_secret=b"k" * 32,
        config_status=lambda: "READY",
        metrics=StorageRuntimeMetrics(),
    )
    selector = pb.StorageFilter(
        wind_farm_id=env.farm,
        device_ids=[device_id],
        device_type=DEVICE_TYPE,
        point_table_id=env.schema.point_table_id,
        data_level=pb.STORAGE_DATA_LEVEL_PROTOCOL,
        point_ids=[POINT_ID],
    )
    selector.start_time.FromMicroseconds(base)
    selector.end_time.FromMicroseconds(base + 1_000_000)
    server = grpc.aio.server()
    rpc.add_StorageServiceServicer_to_server(service, server)
    port = server.add_insecure_port("127.0.0.1:0")
    options = {"metadata": (("authorization", f"Bearer {token}"),), "timeout": 15}
    timings = {"page": [], "aggregate": [], "export": []}
    await server.start()
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            client = rpc.StorageServiceStub(channel)
            # 首轮覆盖翻页中重新绑定，后两轮复查冻结身份和导出内容。
            for run in range(3):
                cursor = ""
                captured = []
                for index in range(5):
                    began = time.perf_counter()
                    page = await client.QuerySamples(
                        pb.QuerySamplesRequest(filter=selector, page_size=8, page_token=cursor),
                        **options,
                    )
                    timings["page"].append(time.perf_counter() - began)
                    (group,) = page.groups
                    assert group.device_id == device_id and group.wind_farm_id == env.farm
                    assert group.point_table_id == env.schema.point_table_id
                    assert group.schema_fingerprint == env.schema.fingerprint
                    assert (
                        group.device_type == DEVICE_TYPE and group.data_level == selector.data_level
                    )
                    (field,) = group.columns
                    assert field.point_id == POINT_ID and field.physical_name == column
                    for row in group.rows:
                        assert unpack_quality_bitmap(row.quality, 1) == (PointQuality.GOOD,)
                        (value,) = row.values
                        assert value.WhichOneof("value") == "value_f64"
                        captured.append((row.sample_time.ToMicroseconds(), value.value_f64))
                    cursor = page.next_page_token
                    assert page.complete == (index == 4) == (not cursor)
                    if run == index == 0:
                        before = env.metadata.list_device_bindings()
                        rejected = await manager.reload()
                        assert rejected.result == "RESTART_REQUIRED"
                        assert rejected.config_hash == initial.config_hash
                        assert manager.current.resource is initial
                        assert env.metadata.list_device_bindings() == before
                        applied = await manager.reload()
                        assert applied.result == "APPLIED"
                        assert applied.config_hash == rotated.config_hash
                        assert manager.current.resource is rotated
                        assert (await manager.reload()).result == "UNCHANGED"
                        new_id = device_config_identity(device, revised)
                        assert resolver.archive.load_device(new_id).point_table == revised
                        assert len(env.metadata.list_device_bindings()) == len(before) + 1
                        assert device_config_identity(device, revised) != config_id
                        assert (
                            resolver.archive.load_device(config_id).point_table == env.point_table
                        )
                assert captured == expected
                for operation, target in zip(
                    (
                        pb.STORAGE_AGGREGATION_COUNT,
                        pb.STORAGE_AGGREGATION_MIN,
                        pb.STORAGE_AGGREGATION_MAX,
                        pb.STORAGE_AGGREGATION_AVG,
                    ),
                    reference,
                    strict=True,
                ):
                    began = time.perf_counter()
                    result = await client.QueryAggregates(
                        pb.QueryAggregatesRequest(
                            filter=selector,
                            aggregation=operation,
                            window_ms=1000,
                            page_size=8,
                        ),
                        **options,
                    )
                    timings["aggregate"].append(time.perf_counter() - began)
                    assert result.complete and not result.next_page_token
                    (item,) = result.items
                    assert item.good_count == item.valid_count == len(expected)
                    assert item.column.point_id == POINT_ID and item.missing_count == 0
                    kind = item.result.WhichOneof("value")
                    assert kind and getattr(item.result, kind) == float(target)
                began = time.perf_counter()
                task = await client.CreateExport(
                    pb.CreateExportRequest(
                        request_id=uuid.uuid4().hex, filter=selector, export_format="json"
                    ),
                    **options,
                )
                async with asyncio.timeout(20):
                    while task.state in (
                        pb.STORAGE_TASK_STATE_QUEUED,
                        pb.STORAGE_TASK_STATE_RUNNING,
                    ):
                        await asyncio.sleep(0.01)
                        task = await client.GetExportTask(
                            pb.GetStorageTaskRequest(task_id=task.task_id), **options
                        )
                timings["export"].append(time.perf_counter() - began)
                assert task.state == pb.STORAGE_TASK_STATE_SUCCEEDED and task.integrity_verified
                assert not task.artifact_path
                content = bytearray()
                async for block in client.ReadExport(
                    pb.ExportReadRequest(
                        task_id=task.task_id,
                        artifact_id=task.artifact_id,
                        wind_farm_id=selector.wind_farm_id,
                    ),
                    **options,
                ):
                    assert block.offset == len(content) and 0 < len(block.data) <= 1048576
                    content.extend(block.data)
                assert bytes(content) == (root / task.artifact_id).read_bytes()
                assert (
                    len(content) == task.size_bytes
                    and hashlib.sha256(content).hexdigest() == task.sha256
                )
                (exported,) = json.loads(content)["groups"]
                assert exported["device_config_id"] == config_id
                assert exported["schema_fingerprint"] == env.schema.fingerprint
                assert exported["rows"] == [
                    {"sample_time_us": stamp, "points": {POINT_ID: [v, int(PointQuality.GOOD)]}}
                    for stamp, v in expected
                ]
    finally:
        await server.stop(0)
        await jobs.close()
    for name, samples in timings.items():
        record_property(f"{name}_count", len(samples))
        for percentile in (50, 95, 99):
            pos = math.ceil(len(samples) * percentile / 100) - 1
            record_property(f"{name}_p{percentile}_ms", sorted(samples)[pos] * 1000)
