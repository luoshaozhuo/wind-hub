"""P1-A 独立复测：真实 TDengine 3.3.6.13 工件与三方联合预检（任务 §4/§6）。

真实生产链路构建恢复集：生产摄取写入真实 TDengine 宽表与 READY 登记、
真实 taosdump(3.3.6.13, PTY 受控流程)产出 Farm 工件、真实 SQLite 实例
账本工件、真实 Kafka Checkpoint。三方证据联合通过预检且仅返回
PREFLIGHT_ONLY；任何真实工件篡改一律 fail-closed。

taosdump 不在 PATH 时按 NOT_RUN 跳过，不以任何替代物冒充真实备份。
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections.abc import Iterator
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
from core.domain.kafka_wire import WideDataLevel, WideIdentity
from storage_service.application.config import BackupConfig
from storage_service.application.ingestion_contract import KafkaRecord
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.application.offsets import PartitionOffsets
from storage_service.application.wide_ingestion import WideIngestionService
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.adapters.outbound.tdengine_backend import TDengineBackend
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeTDengineBackup
from storage_service.infrastructure.instance_ledger_backup import backup_instance_ledger
from storage_service.infrastructure.instance_recovery_preflight import (
    observe_kafka_checkpoint,
    verify_recovery_set,
    write_kafka_checkpoint,
)
from tests.fixtures.services import r5_stack
from tests.fixtures.services.r5_stack import R5Stack
from tests.storage_service.config_factory import build_storage_config
from tests.support.kafka_wire import build_record, point_entry, routed

pytestmark = [
    pytest.mark.module,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.kafka,
    pytest.mark.fault_injection,
    pytest.mark.recovery,
]

_DEVICE_TYPE = "wind_turbine"
_POINT_COUNT = 3


@pytest.fixture(scope="module")
def stack() -> Iterator[R5Stack]:
    if not r5_stack.docker_available():
        pytest.skip("NOT_RUN: docker daemon unavailable")
    value = r5_stack.up_stack()
    try:
        yield value
    finally:
        r5_stack.down_stack(value)


_ROUTES: dict[str, Any] = {}


class _Resolver:
    routes = _ROUTES

    def __init__(self, schemas: dict[str, WideSchema]) -> None:
        self._schemas = schemas

    async def resolve_wide_schema(
        self, record: WideIdentity, *, type_mapping: object, max_row_bytes: int
    ) -> WideSchema:
        return self._schemas[record.device_config_id]

    def wide_device_type(self, identity: WideIdentity) -> str:
        return _DEVICE_TYPE


def _build_point_table(suffix: str) -> configuration_pb.RuntimePointTable:
    table = configuration_pb.RuntimePointTable(
        table_name=f"recovery_pt_{suffix}", protocol="modbus_tcp"
    )
    for index in range(_POINT_COUNT):
        table.points.add(
            point_name=f"p{index}",
            protocol=table.protocol,
            raw_dtype="float64",
            dtype="float64",
        )
    return table


def _build_device(
    table: configuration_pb.RuntimePointTable, farm: str
) -> configuration_pb.RuntimeDevice:
    return configuration_pb.RuntimeDevice(
        device_id="wtg-recovery-01",
        farm_id=farm,
        protocol=table.protocol,
        point_table_name=table.table_name,
        device_type=_DEVICE_TYPE,
    )


async def _produce_and_commit(bootstrap: str, topic: str, group: str) -> None:
    """真实 Kafka 生产 3 条并为 Group 显式提交 next offset 1。"""
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap)
    await admin.start()
    try:
        await admin.create_topics([NewTopic(topic, num_partitions=1, replication_factor=1)])
    finally:
        await admin.close()
    producer = AIOKafkaProducer(bootstrap_servers=bootstrap)
    await producer.start()
    try:
        for index in range(3):
            await producer.send_and_wait(topic, f"recovery-{index}".encode(), partition=0)
    finally:
        await producer.stop()
    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap, group_id=group, enable_auto_commit=False
    )
    await consumer.start()
    try:
        tp = TopicPartition(topic, 0)
        consumer.assign([tp])
        await consumer.commit({tp: OffsetAndMetadata(1, "")})
    finally:
        await consumer.stop()


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "storage_service.infrastructure.instance_recovery_preflight",
            *args,
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )


async def test_genuine_three_evidence_joint_preflight_and_tamper_rejection(
    stack: R5Stack, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """三方真实证据联合预检通过（仅 PREFLIGHT_ONLY），真实工件篡改一律拒绝。"""
    if shutil.which("taosdump") is None:
        pytest.skip("NOT_RUN: host taosdump utility unavailable")

    farm = f"farm-recovery-{uuid4().hex[:8]}"
    suffix = uuid4().hex[:8]
    topic = f"recovery-{suffix}"
    group = f"grp-{suffix}"
    monkeypatch.setenv("WIND_HUB_TDENGINE_USER", "root")
    monkeypatch.setenv("WIND_HUB_TDENGINE_PASSWORD", "taosdata")

    # ---- 1. 生产语义闭包：真实 PointTable/Device 内容身份 + 语义归档 ----
    table = _build_point_table(suffix)
    device = _build_device(table, farm)
    point_table_id = point_table_identity(table)
    device_config_id = device_config_identity(device, table)
    schema = WideSchema.build(
        point_table_id=point_table_id,
        data_level=WideDataLevel.PROTOCOL,
        points=tuple(PhysicalPoint(f"p{index}", "DOUBLE") for index in range(_POINT_COUNT)),
        max_row_bytes=65536,
    )
    archive = SemanticBindingArchive(tmp_path / "semantic")
    archive.pin(device, table)
    metadata_path = tmp_path / f"metadata-{suffix}.sqlite3"
    metadata = MetadataStore(metadata_path)
    metadata.open()
    try:
        metadata.register_semantic_binding(
            SemanticBinding(
                device=device,
                point_table=table,
                device_config_id=device_config_id,
                point_table_id=point_table_id,
            )
        )
        # ---- 2. 生产摄取：真实 TDengine 宽表 + READY 登记 + 身份预约 ----
        base = build_storage_config()
        tdengine = base.tdengine.model_copy(update={"endpoint": stack.tdengine_rest})
        config = base.model_copy(
            update={
                "tdengine": tdengine,
                "allowed_wind_farms": [farm],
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
            resolver=_Resolver({device_config_id: schema}),
            evidence=metadata,
            metrics=StorageRuntimeMetrics(),
            allowed_wind_farms=frozenset({farm}),
            type_mapping=config.tdengine.type_mapping,
            max_batch_rows=1000,
            max_batch_bytes=8_388_608,
            writer_count=1,
        )
        await backend.open()
        try:
            entries = [point_entry(f"p{index}", 1.5 + index) for index in range(_POINT_COUNT)]
            payload = build_record(
                entries,
                batch_id=f"batch-{suffix}",
                wind_farm_id=farm,
                collector_id="collector",
                task_id="task",
                device_id=device.device_id,
                device_type=_DEVICE_TYPE,
                device_config_id=device_config_id,
                point_table_id=point_table_id,
                data_level=WideDataLevel.PROTOCOL.value,
                sample_time="2026-12-09T00:00:00Z",
                publish_time="2026-12-09T00:00:01Z",
            )
            offsets = PartitionOffsets(partition=0, generation=1, next_commit_offset=0)
            result = await service.process(
                generation=1,
                offsets=offsets,
                records=[
                    KafkaRecord(
                        topic=topic,
                        partition=0,
                        offset=0,
                        key=None,
                        value=routed(payload, _ROUTES, 0),
                    )
                ],
            )
            assert result.accepted_records == 1, f"生产摄取必须真实受理: {result!r}"
        finally:
            await backend.close()

        # ---- 3. 生产备份：真实 taosdump(PTY 受控)产出 Farm 工件 ----
        task_id = uuid4().hex
        farm_archive = tmp_path / "backups" / task_id
        _artifact, size, digest = await NativeTDengineBackup(
            config=config, metadata=metadata, archive=archive
        ).backup(task_id=task_id, wind_farm_id=farm)
        assert size > 0 and len(digest) == 64
    finally:
        metadata.close()

    # ---- 4. 真实 SQLite 实例账本工件 ----
    ledger_root = tmp_path / "root-ledger"
    ledger_root.mkdir()
    ledger_artifact = ledger_root / "artifact"
    backup_instance_ledger(metadata_path, ledger_artifact)

    # ---- 5. 真实 Kafka Checkpoint ----
    await _produce_and_commit(stack.kafka, topic, group)
    checkpoint_path = tmp_path / "kafka-checkpoint.json"
    evidence = await observe_kafka_checkpoint(
        bootstrap_servers=stack.kafka, group_id=group, topics=[topic]
    )
    write_kafka_checkpoint(checkpoint_path, evidence)

    # ---- 6. 三方真实证据联合预检：仅 PREFLIGHT_ONLY ----
    preflight = verify_recovery_set(
        instance_ledger=ledger_artifact,
        farm_archives={farm: farm_archive},
        kafka_checkpoint=checkpoint_path,
        expected_group_id=group,
    )
    assert preflight["result"] == "PREFLIGHT_ONLY"
    assert preflight["restoration_authorized"] is False
    assert preflight["group_id"] == group
    assert set(preflight["farms"]) == {farm}

    # ---- 7. CLI 端到端复核同一真实恢复集 ----
    cli = _run_cli(
        "preflight",
        "--ledger",
        str(ledger_artifact),
        "--kafka-checkpoint",
        str(checkpoint_path),
        "--expected-group-id",
        group,
        "--farm",
        f"{farm}={farm_archive}",
    )
    assert cli.returncode == 0, cli.stderr
    assert json.loads(cli.stdout)["result"] == "PREFLIGHT_ONLY"

    # ---- 8. 真实工件篡改：一律 fail-closed ----
    avro = next(farm_archive.rglob("*.avro"))
    original = avro.read_bytes()
    avro.write_bytes(original + b"TAMPER")
    with pytest.raises(RuntimeError):
        verify_recovery_set(
            instance_ledger=ledger_artifact,
            farm_archives={farm: farm_archive},
            kafka_checkpoint=checkpoint_path,
            expected_group_id=group,
        )
    avro.write_bytes(original)

    binding_file = next((farm_archive / "semantic-bindings").iterdir())
    binding_original = binding_file.read_bytes()
    binding_file.write_bytes(binding_original + b"X")
    with pytest.raises(RuntimeError):
        verify_recovery_set(
            instance_ledger=ledger_artifact,
            farm_archives={farm: farm_archive},
            kafka_checkpoint=checkpoint_path,
            expected_group_id=group,
        )
    binding_file.write_bytes(binding_original)

    stray = farm_archive / "extra-unlisted.avro"
    stray.write_bytes(b"unlisted")
    with pytest.raises(RuntimeError):
        verify_recovery_set(
            instance_ledger=ledger_artifact,
            farm_archives={farm: farm_archive},
            kafka_checkpoint=checkpoint_path,
            expected_group_id=group,
        )

    # 恢复原状后再次确认干净工件仍可复核（幂等、无一票否决残留）。
    stray.unlink()
    again = verify_recovery_set(
        instance_ledger=ledger_artifact,
        farm_archives={farm: farm_archive},
        kafka_checkpoint=checkpoint_path,
        expected_group_id=group,
    )
    assert again["result"] == "PREFLIGHT_ONLY"
