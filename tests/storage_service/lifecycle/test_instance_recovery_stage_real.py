"""P1-A 集中验收：真实物理恢复 staging 与失败隔离（任务 §5/§7）。

真实 Kafka 3.9.1 + 生产 TDengine 3.3.6.13 + 真实 taosdump 3.3.6.13 + 真实
SQLite（含身份归档）：业务写入 → 归档迁移 → 实例账本/归档备份 → 全 Farm
taosdump → 真实 Kafka 位点 → 联合预检 → 向独立空白 TDengine 原生恢复 →
独立 SQL 读回值/时间/质量/身份 → 位点与未确认/Blocked 复核 → 断言
STAGED_NOT_ACTIVATED 且未改生产 Group Offset。

taosdump/归档卷缺失按 NOT_RUN 跳过；600 秒正式工况未执行（NOT_RUN），
仅做短窗容量探测并如实报告实测值。
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.structs import OffsetAndMetadata

from contracts import configuration_pb2 as configuration_pb
from core.configuration.semantic_archive import SemanticBinding, SemanticBindingArchive
from core.configuration.semantic_identity import (
    device_config_identity,
    point_table_identity,
)
from storage_service.application.config import BackupConfig
from storage_service.application.ingestion_contract import KafkaRecord
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.application.offsets import PartitionOffsets
from storage_service.application.wide_ingestion import WideIngestionService
from storage_service.domain.quality_bitmap import PointQuality, unpack_quality_bitmap
from storage_service.domain.wide_record import WideDataLevel, WideIdentity
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.adapters.outbound.tdengine_backend import TDengineBackend
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeTDengineBackup
from storage_service.infrastructure.identity_archive import migrate_identity_archive
from storage_service.infrastructure.instance_ledger_backup import backup_instance_ledger
from storage_service.infrastructure.instance_recovery_preflight import (
    RecoveryPreflightError,
    observe_kafka_checkpoint,
    write_kafka_checkpoint,
)
from storage_service.infrastructure.instance_recovery_stage import (
    _restore_dump,
    stage_recovery,
)
from tests.fixtures.services import r5_stack
from tests.fixtures.services.r5_stack import R5Stack
from tests.storage_service.config_factory import build_storage_config
from tests.support.kafka_wire_v3 import build_record, encode_record, point_entry

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.kafka,
    pytest.mark.fault_injection,
    pytest.mark.recovery,
]

_DEVICE_TYPE = "wind_turbine"
_FARMS = ("farm-r1", "farm-r2")
_SYSTEM_DATABASES = {"information_schema", "performance_schema", "log"}


@pytest.fixture(scope="module")
def stack() -> Iterator[R5Stack]:
    if not r5_stack.docker_available():
        pytest.skip("NOT_RUN: docker daemon unavailable")
    value = r5_stack.up_stack()
    try:
        yield value
    finally:
        r5_stack.down_stack(value)


class _Target:
    def __init__(self, container: str, host: str, port: int) -> None:
        self.container = container
        self.host = host
        self.port = port


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_target_ready(port: int, deadline: float) -> None:
    import taosws

    last: Exception | None = None
    while time.monotonic() < deadline:
        try:
            connection = taosws.connect(
                user="root", password="taosdata", host="127.0.0.1", port=port, read_timeout="5s"
            )
            try:
                list(connection.query("SELECT SERVER_VERSION()"))
            finally:
                connection.close()
            return
        except Exception as exc:  # noqa: BLE001 - 启动窗口内错误均属就绪等待
            last = exc
            time.sleep(1.0)
    raise AssertionError(f"isolated TDengine target not ready: {last}")


@pytest.fixture
def target() -> Iterator[_Target]:
    """独立空白 TDengine 恢复目标（唯一容器，测试后销毁）。"""
    if not r5_stack.docker_available():
        pytest.skip("NOT_RUN: docker daemon unavailable")
    port = _free_port()
    container = f"stage-b-target-{uuid4().hex[:8]}"
    created = subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            container,
            "-p",
            f"127.0.0.1:{port}:6041",
            "tdengine/tdengine:3.3.6.13",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if created.returncode != 0:
        pytest.skip(f"NOT_RUN: cannot start isolated TDengine target: {created.stderr.strip()}")
    try:
        _wait_target_ready(port, time.monotonic() + 90)
        yield _Target(container, "127.0.0.1", port)
    finally:
        subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=60)


class _Resolver:
    def __init__(self, schemas: dict[str, WideSchema]) -> None:
        self._schemas = schemas

    async def resolve_wide_schema(
        self, record: WideIdentity, *, type_mapping: object, max_row_bytes: int
    ) -> WideSchema:
        return self._schemas[record.device_config_id]

    def wide_device_type(self, identity: WideIdentity) -> str:
        return _DEVICE_TYPE


class _Evidence:
    """P1-A 摄取用独立证据面：保留生产围栏语义并可事后检查。"""

    def __init__(self, metadata: MetadataStore) -> None:
        self._metadata = metadata
        self.confirmed: list[int] = []

    def reserve_kafka_records(self, records: list[tuple[str, bytes, str, int, int]]) -> int | None:
        return self._metadata.reserve_kafka_records(records)

    def block_partition(
        self, topic: str, partition: int, offset: int, reason: str, payload: bytes
    ) -> None:
        self._metadata.block_partition(topic, partition, offset, reason, payload)


def _build_schema(suffix: str, farm: str) -> tuple[WideSchema, configuration_pb.RuntimePointTable]:
    table = configuration_pb.RuntimePointTable(
        table_name=f"recovery_pt_{suffix}", protocol="modbus_tcp"
    )
    for index in range(3):
        table.points.add(
            point_name=f"p{index}",
            protocol=table.protocol,
            raw_dtype="float64",
            dtype="float64",
        )
    point_table_id = point_table_identity(table)
    schema = WideSchema.build(
        point_table_id=point_table_id,
        data_level=WideDataLevel.PROTOCOL,
        points=tuple(PhysicalPoint(f"p{index}", "DOUBLE") for index in range(3)),
        max_row_bytes=65536,
    )
    return schema, table


def _build_device(
    table: configuration_pb.RuntimePointTable, farm: str, suffix: str
) -> configuration_pb.RuntimeDevice:
    return configuration_pb.RuntimeDevice(
        device_id=f"wtg-recovery-{suffix}",
        farm_id=farm,
        protocol=table.protocol,
        point_table_name=table.table_name,
        device_type=_DEVICE_TYPE,
    )


def _record_payload(
    *,
    schema: WideSchema,
    farm: str,
    device: configuration_pb.RuntimeDevice,
    device_config_id: str,
    offset: int,
    timestamp_us: int,
) -> KafkaRecord:
    entries = [
        point_entry(schema.columns[0].point_id, 1.25, quality="good"),
        point_entry(schema.columns[1].point_id, 2.5, quality="bad"),
        point_entry(schema.columns[2].point_id, None, quality="not_collected"),
    ]
    sample_time = (
        datetime.fromtimestamp(timestamp_us / 1_000_000, tz=UTC)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )
    payload = build_record(
        entries,
        batch_id=f"batch-{offset}",
        wind_farm_id=farm,
        collector_id="collector",
        task_id="task",
        device_id=device.device_id,
        device_type=_DEVICE_TYPE,
        device_config_id=device_config_id,
        point_table_id=schema.point_table_id,
        data_level=WideDataLevel.PROTOCOL.value,
        sample_time=sample_time,
        publish_time=sample_time,
    )
    return KafkaRecord(
        topic="WILL_BE_REPLACED",
        partition=0,
        offset=offset,
        key=f"{farm}:{device.device_id}".encode(),
        value=encode_record(payload),
    )


def _run_cli(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "python3",
            "-m",
            "storage_service.infrastructure.instance_recovery_stage",
            *args,
        ],
        capture_output=True,
        text=True,
        timeout=600,
        env=env,
    )


async def _build_recovery_set(
    stack: R5Stack, volume: dict[str, Any], tmp_path: Path
) -> dict[str, Any]:
    """真实链路构建恢复集：摄取→迁移→备份→taosdump→Kafka 位点证据。"""
    os.environ["WIND_HUB_TDENGINE_USER"] = "root"
    os.environ["WIND_HUB_TDENGINE_PASSWORD"] = "taosdata"
    suffix = uuid4().hex[:8]
    topic = f"recovery-stage-{suffix}"
    group = f"grp-stage-{suffix}"
    metadata_path = volume["meta_root"] / f"metadata-{suffix}.sqlite3"
    config_root = tmp_path / "config"
    config_root.mkdir()

    # ---- 1. 两个 Farm 的真实业务写入（生产摄取→真实 TDengine）----
    schemas: dict[str, WideSchema] = {}
    devices: dict[str, configuration_pb.RuntimeDevice] = {}
    config_ids: dict[str, str] = {}
    archive = SemanticBindingArchive(config_root / "semantic")
    metadata = MetadataStore(metadata_path)
    metadata.open()
    try:
        resolver_schemas: dict[str, WideSchema] = {}
        for farm in _FARMS:
            schema, table = _build_schema(f"{suffix}-{farm}", farm)
            device = _build_device(table, farm, f"{suffix}-{farm}")
            config_id = device_config_identity(device, table)
            schemas[farm] = schema
            devices[farm] = device
            config_ids[farm] = config_id
            resolver_schemas[config_id] = schema
            archive.pin(device, table)
            metadata.register_semantic_binding(
                SemanticBinding(
                    device=device,
                    point_table=table,
                    device_config_id=config_id,
                    point_table_id=schema.point_table_id,
                )
            )
        base = build_storage_config()
        tdengine = base.tdengine.model_copy(update={"endpoint": stack.tdengine_rest})
        config = base.model_copy(
            update={
                "tdengine": tdengine,
                "allowed_wind_farms": list(_FARMS),
                "backup": BackupConfig(
                    enabled=True,
                    root=tmp_path / "backups",
                    max_jobs=1,
                    max_bytes=53687091200,
                    timeout_s=120,
                ),
            }
        )
        backend = TDengineBackend(config=config, metadata=metadata)
        service = WideIngestionService(
            storage=backend,
            resolver=_Resolver(resolver_schemas),
            evidence=metadata,
            metrics=StorageRuntimeMetrics(),
            allowed_wind_farms=frozenset(_FARMS),
            type_mapping=config.tdengine.type_mapping,
            max_batch_rows=1000,
            max_batch_bytes=8_388_608,
            writer_count=1,
        )
        await backend.open()
        try:
            timestamp_us = int(time.time() * 1_000_000)
            for offset, farm in enumerate(_FARMS):
                record = _record_payload(
                    schema=schemas[farm],
                    farm=farm,
                    device=devices[farm],
                    device_config_id=config_ids[farm],
                    offset=offset,
                    timestamp_us=timestamp_us,
                )
                record = KafkaRecord(
                    topic=topic,
                    partition=record.partition,
                    offset=record.offset,
                    key=record.key,
                    value=record.value,
                )
                offsets = PartitionOffsets(partition=0, generation=1, next_commit_offset=offset)
                result = await service.process(generation=1, offsets=offsets, records=[record])
                assert result.accepted_records == 1, f"摄取必须受理: {result!r}"
        finally:
            await backend.close()
        # 分区 1 在 offset 1 处为 Poison 记录（Blocked 围栏），必须先入账本
        # 才能被备份工件与联合恢复证据携带。
        metadata.block_partition(topic, 1, 1, "REPLAY_IDENTITY_CONFLICT", b"poison")
    finally:
        metadata.close()

    # ---- 2. 身份归档迁移（离线：必须已释放独占锁）----
    migrated = migrate_identity_archive(metadata_path, batch_size=500)
    assert migrated == len(_FARMS)

    # ---- 3. 全 Farm 真实 taosdump 备份（重开账本只读查询面）----
    farm_archives: dict[str, Path] = {}
    metadata = MetadataStore(metadata_path)
    metadata.open()
    try:
        for farm in _FARMS:
            task_id = uuid4().hex
            _, size, digest = await NativeTDengineBackup(
                config=config, metadata=metadata, archive=archive
            ).backup(task_id=task_id, wind_farm_id=farm)
            assert size > 0 and len(digest) == 64
            farm_archives[farm] = tmp_path / "backups" / task_id
    finally:
        metadata.close()

    # ---- 4. 离线实例备份：主库 + 归档 ----
    ledger_root = tmp_path / "ledger-root"
    ledger_root.mkdir()
    ledger_artifact = ledger_root / "artifact"
    backup_instance_ledger(metadata_path, ledger_artifact)
    assert (ledger_artifact / "identity_archive.sqlite3").is_file()

    # ---- 5. 真实 Kafka 位点证据（含 Blocked 分区）----
    admin = AIOKafkaAdminClient(bootstrap_servers=stack.kafka)
    await admin.start()
    try:
        await admin.create_topics([NewTopic(topic, num_partitions=2, replication_factor=1)])
    finally:
        await admin.close()
    producer = AIOKafkaProducer(bootstrap_servers=stack.kafka)
    await producer.start()
    try:
        for index in range(3):
            await producer.send_and_wait(topic, f"p0-{index}".encode(), partition=0)
        for index in range(2):
            await producer.send_and_wait(topic, f"p1-{index}".encode(), partition=1)
    finally:
        await producer.stop()
    consumer = AIOKafkaConsumer(
        bootstrap_servers=stack.kafka, group_id=group, enable_auto_commit=False
    )
    await consumer.start()
    try:
        assignment = [TopicPartition(topic, 0), TopicPartition(topic, 1)]
        consumer.assign(assignment)
        await consumer.commit(
            {
                TopicPartition(topic, 0): OffsetAndMetadata(2, ""),
                TopicPartition(topic, 1): OffsetAndMetadata(1, ""),
            }
        )
    finally:
        await consumer.stop()
    checkpoint_path = tmp_path / "kafka-checkpoint.json"
    evidence = await observe_kafka_checkpoint(
        bootstrap_servers=stack.kafka, group_id=group, topics=[topic]
    )
    write_kafka_checkpoint(checkpoint_path, evidence)
    return {
        "ledger": ledger_artifact,
        "archives": farm_archives,
        "checkpoint": checkpoint_path,
        "group": group,
        "topic": topic,
        "schemas": schemas,
        "devices": devices,
        "config_ids": config_ids,
        "timestamp_us": timestamp_us,
        "bootstrap": stack.kafka,
        "stage_root": tmp_path / "stage-root",
    }


async def _read_committed(bootstrap: str, group: str, topic: str) -> dict[int, int | None]:
    from aiokafka import AIOKafkaConsumer

    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap, group_id=group, enable_auto_commit=False
    )
    await consumer.start()
    try:
        result: dict[int, int | None] = {}
        for partition in (0, 1):
            value = await consumer.committed(TopicPartition(topic, partition))
            result[partition] = None if value is None else int(value)
        return result
    finally:
        await consumer.stop()


def _target_sql(target: _Target, sql: str, *, database: str | None = None) -> list[list[Any]]:
    import taosws

    connection = taosws.connect(
        user="root",
        password="taosdata",
        host=target.host,
        port=target.port,
        read_timeout="10s",
    )
    try:
        cursor = connection.query(f"{sql}" if database is None else sql)
        return [list(row) for row in cursor]
    finally:
        connection.close()


# ---------------------------------------------------------------------------
# 主链路：真实物理恢复证据（§5.1-§5.10）
# ---------------------------------------------------------------------------


async def test_full_isolated_physical_recovery_evidence(
    stack: R5Stack, target: _Target, volume: dict[str, Any], tmp_path: Path
) -> None:
    """完整真实恢复链路：写入→备份→预检→隔离恢复→独立读回→位点复核。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")
    set_ = await _build_recovery_set(stack, volume, tmp_path)
    before_offsets = await _read_committed(set_["bootstrap"], set_["group"], set_["topic"])
    assert before_offsets == {0: 2, 1: 1}

    result = await stage_recovery(
        instance_ledger=set_["ledger"],
        farm_archives=set_["archives"],
        kafka_checkpoint=set_["checkpoint"],
        expected_group_id=set_["group"],
        kafka_bootstrap=set_["bootstrap"],
        stage_root=set_["stage_root"],
        target_host=target.host,
        target_port=target.port,
        target_user="root",
        target_password="taosdata",
    )
    # STAGED_NOT_ACTIVATED 不是生产恢复完成；断言其边界语义。
    assert result["result"] == "STAGED_NOT_ACTIVATED"
    assert result["restoration_authorized"] is False
    assert result["kafka_offsets_modified"] is False
    state = (set_["stage_root"] / "recovery_state").read_text()
    assert state.strip() == "STAGED_NOT_ACTIVATED"
    assert set(result["physical_readback"]) == {WideSchema.database_name(farm) for farm in _FARMS}

    # ---- 独立 SQL 读回：历史值、时间、质量、身份 ----
    for farm in _FARMS:
        schema: WideSchema = set_["schemas"][farm]
        database = WideSchema.database_name(farm)
        table = schema.subtable_name(set_["devices"][farm].device_id)
        columns = ", ".join(
            ["ts"] + [column.column_name for column in schema.columns] + ["quality"]
        )
        rows = _target_sql(target, f"SELECT {columns} FROM {database}.{table}")
        assert len(rows) == 1, f"{farm} 恢复后应恰有一行历史"
        row = rows[0]
        ts_value = row[0]
        if isinstance(ts_value, str):
            parsed = datetime.fromisoformat(ts_value.replace(" ", "T"))
            observed_us = int(parsed.timestamp() * 1_000_000)
        else:
            observed_us = int(ts_value.timestamp() * 1_000_000)
        assert abs(observed_us - set_["timestamp_us"]) <= 1, "时间必须保真"
        assert row[1] == 1.25, "good 点历史值必须保真"
        assert row[2] == 2.5, "bad 点历史值必须保真"
        assert row[3] is None, "not_collected 点必须为 NULL"
        qualities = unpack_quality_bitmap(bytes(row[4]), point_count=3)
        assert qualities == (
            PointQuality.GOOD,
            PointQuality.BAD,
            PointQuality.NOT_COLLECTED,
        ), "质量位图必须保真"
        tags = _target_sql(target, f"SHOW TAGS FROM {database}.{table}")
        tag_map: dict[str, str] = {}
        for item in tags:
            if len(item) == 6:  # TDengine 3.x: table, db, stable, field, type, value
                tag_map[str(item[3])] = str(item[5])
            elif len(item) == 4:  # Table, Field, Type, Value
                tag_map[str(item[1])] = str(item[3])
            else:
                tag_map[str(item[0])] = str(item[2])
        assert tag_map["device_id"] == set_["devices"][farm].device_id
        assert tag_map["point_table_id"] == schema.point_table_id
        assert tag_map["device_type"] == _DEVICE_TYPE

    # ---- 位点/未确认前缀/Blocked 复核 + 生产 Offset 未被改动 ----
    after_offsets = await _read_committed(set_["bootstrap"], set_["group"], set_["topic"])
    assert after_offsets == before_offsets, "staging 不得改动生产 Kafka Group Offset"
    # 账本证据仍在原始工件内（staging 只复制不动原件）。
    with sqlite3.connect(
        f"{(set_['ledger'] / 'instance_ledger.sqlite3').as_uri()}?mode=ro", uri=True
    ) as db:
        assert db.execute("SELECT count(*) FROM blocked_partitions").fetchone() == (1,)


# ---------------------------------------------------------------------------
# §5.11 失败隔离：taosdump 中断 / SQLite 复制中断 / Kafka 连接中断
# ---------------------------------------------------------------------------


async def test_native_restore_interruption_leaves_failed_state(
    stack: R5Stack,
    target: _Target,
    volume: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """原生恢复中断：状态必须停留 FAILED，绝不发布 STAGED（§5.11/§7）。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")
    set_ = await _build_recovery_set(stack, volume, tmp_path)
    import storage_service.infrastructure.instance_recovery_stage as stage_module

    real_restore = stage_module._restore_dump
    farms = sorted(set_["archives"])
    calls = {"n": 0}

    async def interrupted(**kwargs: Any) -> None:
        calls["n"] += 1
        if calls["n"] > 1:
            raise RecoveryPreflightError("injected native restore interruption")
        await real_restore(**kwargs)

    monkeypatch.setattr(stage_module, "_restore_dump", interrupted)
    with pytest.raises(RecoveryPreflightError, match="injected native restore interruption"):
        await stage_recovery(
            instance_ledger=set_["ledger"],
            farm_archives={farm: set_["archives"][farm] for farm in farms},
            kafka_checkpoint=set_["checkpoint"],
            expected_group_id=set_["group"],
            kafka_bootstrap=set_["bootstrap"],
            stage_root=tmp_path / "stage-interrupted",
            target_host=target.host,
            target_port=target.port,
            target_user="root",
            target_password="taosdata",
        )
    assert calls["n"] == 2
    assert (tmp_path / "stage-interrupted" / "recovery_state").read_text().strip() == "FAILED"


async def test_sqlite_copy_interruption_leaves_failed_state(
    stack: R5Stack,
    target: _Target,
    volume: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SQLite 复制中断：FAILED 隔离、无成功标记（§5.11）。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")
    set_ = await _build_recovery_set(stack, volume, tmp_path)

    def broken_copy(source: Any, target_stream: Any, *args: Any, **kwargs: Any) -> None:
        raise OSError("injected sqlite copy interruption")

    monkeypatch.setattr(shutil, "copyfileobj", broken_copy)
    with pytest.raises(OSError, match="injected sqlite copy interruption"):
        await stage_recovery(
            instance_ledger=set_["ledger"],
            farm_archives=set_["archives"],
            kafka_checkpoint=set_["checkpoint"],
            expected_group_id=set_["group"],
            kafka_bootstrap=set_["bootstrap"],
            stage_root=tmp_path / "stage-copy-fail",
            target_host=target.host,
            target_port=target.port,
            target_user="root",
            target_password="taosdata",
        )
    assert (tmp_path / "stage-copy-fail" / "recovery_state").read_text().strip() == "FAILED"


async def test_kafka_interruption_during_staging_is_isolated(
    stack: R5Stack,
    target: _Target,
    volume: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """恢复期间 Kafka 连接中断：终检失败、FAILED 隔离、Group 不受影响（§5.9/§5.11）。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")
    set_ = await _build_recovery_set(stack, volume, tmp_path)
    import storage_service.infrastructure.instance_recovery_stage as stage_module

    real_readback = stage_module._verify_restored_tables

    def readback_then_cut(**kwargs: Any) -> Any:
        # 物理读回完成后切断 Kafka（真实容器 stop），制造终检中断。
        result = real_readback(**kwargs)
        stack.stop_container("kafka")
        return result

    monkeypatch.setattr(stage_module, "_verify_restored_tables", readback_then_cut)
    try:
        with pytest.raises(Exception, match="(?i)kafka|connection|bootstrap|recover"):
            await stage_recovery(
                instance_ledger=set_["ledger"],
                farm_archives=set_["archives"],
                kafka_checkpoint=set_["checkpoint"],
                expected_group_id=set_["group"],
                kafka_bootstrap=set_["bootstrap"],
                stage_root=tmp_path / "stage-kafka-cut",
                target_host=target.host,
                target_port=target.port,
                target_user="root",
                target_password="taosdata",
            )
    finally:
        stack.start_container("kafka")
    assert (tmp_path / "stage-kafka-cut" / "recovery_state").read_text().strip() == "FAILED"
    # 恢复 Kafka 后生产 Group 位点仍在原界（等待 broker 重新就绪）。
    deadline = time.monotonic() + 90
    offsets: dict[int, int | None] | None = None
    while time.monotonic() < deadline:
        try:
            offsets = await _read_committed(set_["bootstrap"], set_["group"], set_["topic"])
            break
        except Exception:  # noqa: BLE001 - broker 重启窗口
            time.sleep(2)
    assert offsets == {0: 2, 1: 1}


# ---------------------------------------------------------------------------
# §5.12 拒绝矩阵：篡改、跨 Farm 混用、错误目标、不完整闭包
# ---------------------------------------------------------------------------


async def test_stage_rejects_tampered_mixed_wrong_target_and_incomplete_set(
    stack: R5Stack,
    target: _Target,
    volume: dict[str, Any],
    tmp_path: Path,
) -> None:
    """四类拒绝：篡改工件、跨 Farm 冒充、非空目标、不完整历史闭包（§5.12）。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")
    set_ = await _build_recovery_set(stack, volume, tmp_path)

    async def attempt(
        *,
        ledger: Path,
        archives: dict[str, Path],
        root: Path,
        target_host: str | None = None,
        target_port: int | None = None,
    ) -> Exception:
        try:
            await stage_recovery(
                instance_ledger=ledger,
                farm_archives=archives,
                kafka_checkpoint=set_["checkpoint"],
                expected_group_id=set_["group"],
                kafka_bootstrap=set_["bootstrap"],
                stage_root=root,
                target_host=target_host or target.host,
                target_port=target_port or target.port,
                target_user="root",
                target_password="taosdata",
            )
        except Exception as exc:  # noqa: BLE001 - 断言拒绝原因
            return exc
        raise AssertionError("staging must reject")

    # 1. 篡改 Farm 工件（追加字节→摘要失配）。
    tampered_root = tmp_path / "tamper-copy"
    shutil.copytree(set_["archives"][_FARMS[0]], tampered_root)
    avro = next(tampered_root.rglob("*.avro"))
    with avro.open("ab") as stream:
        stream.write(b"TAMPER")
    exc = await attempt(
        ledger=set_["ledger"],
        archives={**set_["archives"], _FARMS[0]: tampered_root},
        root=tmp_path / "stage-tampered",
    )
    assert isinstance(exc, RecoveryPreflightError | RuntimeError), exc

    # 2. 跨 Farm 混用（B 的工件冒充 A）。
    exc = await attempt(
        ledger=set_["ledger"],
        archives={_FARMS[0]: set_["archives"][_FARMS[1]], _FARMS[1]: set_["archives"][_FARMS[0]]},
        root=tmp_path / "stage-mixed",
    )
    assert isinstance(exc, RecoveryPreflightError | RuntimeError), exc

    # 3. 不完整历史闭包（账本有两 Farm，只给一套工件）。
    exc = await attempt(
        ledger=set_["ledger"],
        archives={_FARMS[0]: set_["archives"][_FARMS[0]]},
        root=tmp_path / "stage-incomplete",
    )
    assert isinstance(exc, RecoveryPreflightError) and "scopes" in str(exc), exc

    # 4. 错误目标：目标已存在业务库（指向非空/生产实例的等价情形）。
    _target_sql(target, "CREATE DATABASE probe_existing")
    exc = await attempt(
        ledger=set_["ledger"],
        archives=set_["archives"],
        root=tmp_path / "stage-wrong-target",
    )
    assert isinstance(exc, RecoveryPreflightError) and "empty" in str(exc), exc


# ---------------------------------------------------------------------------
# §7 恢复原生进程超时清理
# ---------------------------------------------------------------------------


async def test_restore_dump_timeout_kills_native_process() -> None:
    """taosdump 挂起→超时→kill 并回收，不留僵尸原生进程（§7）。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")

    def _taosdump_processes() -> int:
        count = 0
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                cmdline = (entry / "cmdline").read_bytes()
            except OSError:
                continue
            if b"taosdump" in cmdline:
                count += 1
        return count

    before = _taosdump_processes()
    with pytest.raises(asyncio.TimeoutError):
        await _restore_dump(
            archive=Path("/tmp"),
            host="10.255.255.1",  # 不可路由地址：连接挂起直至超时
            port=6041,
            user="root",
            password="taosdata",
            working_directory=Path("/tmp"),
            timeout_s=2.0,
        )
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and _taosdump_processes() > before:
        time.sleep(0.2)
    assert _taosdump_processes() <= before, "超时后原生进程必须被回收"


# ---------------------------------------------------------------------------
# §6 容量与写入能力探测（600 秒正式工况 NOT_RUN）
# ---------------------------------------------------------------------------


async def test_storage_target_load_capacity_probe(
    stack: R5Stack, volume: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """30 设备×500 点目标负载短窗探测；正式 600 秒工况保持 NOT_RUN。"""
    os.environ["WIND_HUB_TDENGINE_USER"] = "root"
    os.environ["WIND_HUB_TDENGINE_PASSWORD"] = "taosdata"
    point_count = 500
    device_count = 30
    probe_seconds = 20.0
    table = configuration_pb.RuntimePointTable(
        table_name=f"capacity_pt_{uuid4().hex[:8]}", protocol="modbus_tcp"
    )
    for index in range(point_count):
        table.points.add(
            point_name=f"p{index:03d}",
            protocol=table.protocol,
            raw_dtype="float64",
            dtype="float64",
        )
    point_table_id = point_table_identity(table)
    schema = WideSchema.build(
        point_table_id=point_table_id,
        data_level=WideDataLevel.PROTOCOL,
        points=tuple(PhysicalPoint(f"p{index:03d}", "DOUBLE") for index in range(point_count)),
        max_row_bytes=65536,
    )
    farm = "farm-capacity"
    device = configuration_pb.RuntimeDevice(
        device_id="wtg-capacity",
        farm_id=farm,
        protocol=table.protocol,
        point_table_name=table.table_name,
        device_type=_DEVICE_TYPE,
    )
    config_id = device_config_identity(device, table)
    config_root = tmp_path / "config"
    config_root.mkdir()
    archive = SemanticBindingArchive(config_root / "semantic")
    archive.pin(device, table)
    metadata = MetadataStore(volume["meta_root"] / f"capacity-{uuid4().hex[:8]}.sqlite3")
    metadata.open()
    try:
        metadata.register_semantic_binding(
            SemanticBinding(
                device=device,
                point_table=table,
                device_config_id=config_id,
                point_table_id=point_table_id,
            )
        )
        base = build_storage_config()
        tdengine = base.tdengine.model_copy(update={"endpoint": stack.tdengine_rest})
        config = base.model_copy(update={"tdengine": tdengine, "allowed_wind_farms": [farm]})
        backend = TDengineBackend(config=config, metadata=metadata)
        service = WideIngestionService(
            storage=backend,
            resolver=_Resolver({config_id: schema}),
            evidence=metadata,
            metrics=StorageRuntimeMetrics(),
            allowed_wind_farms=frozenset({farm}),
            type_mapping=config.tdengine.type_mapping,
            max_batch_rows=1000,
            max_batch_bytes=8_388_608,
            writer_count=4,
        )
        await backend.open()
        try:
            accepted = 0
            values = 0
            offset = 0
            started = time.monotonic()
            deadline = started + probe_seconds
            while time.monotonic() < deadline:
                batch: list[KafkaRecord] = []
                for _ in range(30):
                    probe_device = f"wtg-{offset % device_count:03d}"
                    entries = [
                        point_entry(f"p{index:03d}", 0.5 + index) for index in range(point_count)
                    ]
                    payload = build_record(
                        entries,
                        batch_id=f"capacity-{offset}",
                        wind_farm_id=farm,
                        collector_id="collector",
                        task_id="task",
                        device_id=probe_device,
                        device_type=_DEVICE_TYPE,
                        device_config_id=config_id,
                        point_table_id=point_table_id,
                        data_level=WideDataLevel.PROTOCOL.value,
                        sample_time="2026-12-09T00:00:00Z",
                        publish_time="2026-12-09T00:00:01Z",
                    )
                    batch.append(
                        KafkaRecord(
                            topic="capacity",
                            partition=0,
                            offset=offset,
                            key=f"{farm}:{probe_device}".encode(),
                            value=encode_record(payload),
                        )
                    )
                    offset += 1
                offsets = PartitionOffsets(
                    partition=0, generation=1, next_commit_offset=batch[0].offset
                )
                result = await service.process(generation=1, offsets=offsets, records=batch)
                accepted += result.accepted_records
                values += result.accepted_records * point_count
            elapsed = time.monotonic() - started
        finally:
            await backend.close()
    finally:
        metadata.close()
    measurements = {
        "probe_seconds": round(elapsed, 2),
        "devices": device_count,
        "points_per_record": point_count,
        "records_accepted": accepted,
        "values_per_second": round(values / elapsed, 1),
        "target_values_per_second": device_count * point_count * 10,
        "formal_600s_run": "NOT_RUN",
    }
    with capsys.disabled():
        print("\nSTORAGE_CAPACITY_PROBE=" + json.dumps(measurements, sort_keys=True))
    assert accepted > 0, "探测必须产生真实受理记录"


# ---------------------------------------------------------------------------
# §8 前置证据：激活准入历史核验（HISTORY_VERIFIED_OWNER_FENCE_REQUIRED）
# ---------------------------------------------------------------------------


async def test_activation_admission_over_real_staged_history(
    stack: R5Stack, target: _Target, volume: dict[str, Any], tmp_path: Path
) -> None:
    """真实 STAGED 集激活前核验：值级历史一致 + 双侧空组 + 边界冻结（§5/§7）。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")
    from storage_service.infrastructure.instance_recovery_admission import (
        verify_activation_admission,
    )

    set_ = await _build_recovery_set(stack, volume, tmp_path)
    stage_root = tmp_path / "stage-admission"
    result = await stage_recovery(
        instance_ledger=set_["ledger"],
        farm_archives=set_["archives"],
        kafka_checkpoint=set_["checkpoint"],
        expected_group_id=set_["group"],
        kafka_bootstrap=set_["bootstrap"],
        stage_root=stage_root,
        target_host=target.host,
        target_port=target.port,
        target_user="root",
        target_password="taosdata",
    )
    assert result["result"] == "STAGED_NOT_ACTIVATED"
    before_offsets = await _read_committed(set_["bootstrap"], set_["group"], set_["topic"])

    admission = await verify_activation_admission(
        stage_root=stage_root,
        instance_ledger=set_["ledger"],
        farm_archives=set_["archives"],
        kafka_checkpoint=set_["checkpoint"],
        kafka_group=set_["group"],
        kafka_bootstrap=set_["bootstrap"],
        source_host="127.0.0.1",
        source_port=int(stack.tdengine_rest.rsplit(":", 1)[1]),
        target_host=target.host,
        target_port=target.port,
        user="root",
        password="taosdata",
    )
    # 明确不授予所有权：OWNER_FENCE_REQUIRED 是给部署权威的证据，不是激活。
    assert admission["result"] == "HISTORY_VERIFIED_OWNER_FENCE_REQUIRED"
    assert admission["restoration_authorized"] is False
    assert admission["kafka_offsets_modified"] is False
    from storage_service.infrastructure.kafka_cluster_identity import describe_kafka_cluster

    assert admission["kafka_cluster_id"] == await describe_kafka_cluster(set_["bootstrap"])
    rows = admission["history_rows_verified"]
    assert sum(rows.values()) == len(_FARMS), rows
    after_offsets = await _read_committed(set_["bootstrap"], set_["group"], set_["topic"])
    assert after_offsets == before_offsets, "激活准入不得改动生产 Group Offset"


async def test_activation_admission_rejects_marker_drift_and_active_group(
    stack: R5Stack, target: _Target, volume: dict[str, Any], tmp_path: Path
) -> None:
    """错误标记/位点漂移/活动成员任一存在即拒绝激活准入（§5/§6/§7）。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")
    from aiokafka import AIOKafkaConsumer

    from storage_service.infrastructure.instance_recovery_admission import (
        verify_activation_admission,
    )

    set_ = await _build_recovery_set(stack, volume, tmp_path)
    stage_root = tmp_path / "stage-admission-negative"
    await stage_recovery(
        instance_ledger=set_["ledger"],
        farm_archives=set_["archives"],
        kafka_checkpoint=set_["checkpoint"],
        expected_group_id=set_["group"],
        kafka_bootstrap=set_["bootstrap"],
        stage_root=stage_root,
        target_host=target.host,
        target_port=target.port,
        target_user="root",
        target_password="taosdata",
    )
    common: dict[str, Any] = {
        "instance_ledger": set_["ledger"],
        "farm_archives": set_["archives"],
        "kafka_checkpoint": set_["checkpoint"],
        "kafka_group": set_["group"],
        "kafka_bootstrap": set_["bootstrap"],
        "source_host": "127.0.0.1",
        "source_port": int(stack.tdengine_rest.rsplit(":", 1)[1]),
        "target_host": target.host,
        "target_port": target.port,
        "user": "root",
        "password": "taosdata",
    }
    # 1. 错误 stage 标记。
    (stage_root / "recovery_state").write_text("FAILED\n", encoding="ascii")
    with pytest.raises(RecoveryPreflightError, match="not safely staged"):
        await verify_activation_admission(stage_root=stage_root, **common)
    (stage_root / "recovery_state").write_text("STAGED_NOT_ACTIVATED\n", encoding="ascii")

    # 2. 活动 Consumer 重入 → 空组检查拒绝。
    old_owner = AIOKafkaConsumer(
        set_["topic"], bootstrap_servers=set_["bootstrap"], group_id=set_["group"]
    )
    await old_owner.start()
    try:
        with pytest.raises(RecoveryPreflightError, match="remains active"):
            await verify_activation_admission(stage_root=stage_root, **common)
    finally:
        await old_owner.stop()

    # 3. 位点漂移（真实推进 Group）→ 边界拒绝，且全程零 Commit。
    from aiokafka import TopicPartition
    from aiokafka.structs import OffsetAndMetadata

    drifter = AIOKafkaConsumer(
        bootstrap_servers=set_["bootstrap"],
        group_id=set_["group"],
        enable_auto_commit=False,
    )
    await drifter.start()
    try:
        tp = TopicPartition(set_["topic"], 0)
        drifter.assign([tp])
        await drifter.commit({tp: OffsetAndMetadata(3, "")})
    finally:
        await drifter.stop()
    with pytest.raises(RecoveryPreflightError):
        await verify_activation_admission(stage_root=stage_root, **common)


async def test_stage_rejects_cross_farm_semantic_binding_conflict(
    stack: R5Stack, target: _Target, volume: dict[str, Any], tmp_path: Path
) -> None:
    """跨 Farm 同名语义绑定异值：stage 复制必须拒绝（§7 绑定冲突）。"""
    import hashlib

    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")
    set_ = await _build_recovery_set(stack, volume, tmp_path)
    first, second = sorted(_FARMS)
    first_manifest = json.loads((set_["archives"][first] / "storage_manifest.json").read_bytes())
    shared_id = next(iter(first_manifest["historical_configuration"]["archive_sha256"]))
    # 伪造：第二 Farm 的工件携带同名绑定文件但内容（摘要）不同。
    forged_root = tmp_path / "forged-second"
    shutil.copytree(set_["archives"][second], forged_root)
    forged_content = b"forged-binding-content"
    forged_binding = forged_root / "semantic-bindings" / f"{shared_id}.binding"
    forged_binding.write_bytes(forged_content)
    os.chmod(forged_binding, 0o600)
    forged_manifest_path = forged_root / "storage_manifest.json"
    forged = json.loads(forged_manifest_path.read_text())
    forged["historical_configuration"]["archive_sha256"][shared_id] = hashlib.sha256(
        forged_content
    ).hexdigest()
    data = (forged_root / "semantic-bindings" / f"{shared_id}.binding").read_bytes()
    forged["files"].append(
        [
            f"semantic-bindings/{shared_id}.binding",
            len(data),
            hashlib.sha256(data).hexdigest(),
        ]
    )
    forged["total_bytes"] += len(data)
    forged.pop("sha256")
    forged["sha256"] = hashlib.sha256(
        json.dumps(forged, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    forged_manifest_path.write_text(json.dumps(forged, sort_keys=True, separators=(",", ":")))
    archives = {**set_["archives"], second: forged_root}
    stage_root = tmp_path / "stage-binding-conflict"
    with pytest.raises(RecoveryPreflightError, match="changed across Farms"):
        await stage_recovery(
            instance_ledger=set_["ledger"],
            farm_archives=archives,
            kafka_checkpoint=set_["checkpoint"],
            expected_group_id=set_["group"],
            kafka_bootstrap=set_["bootstrap"],
            stage_root=stage_root,
            target_host=target.host,
            target_port=target.port,
            target_user="root",
            target_password="taosdata",
        )
    assert (stage_root / "recovery_state").read_text().strip() == "FAILED"
