"""真实停机恢复端到端验收（任务五：阶段 A-F）。

真实 Kafka 3.9.1 + TDengine 3.3.6.13 + taosdump 3.3.6.13 + SQLite +
Storage Service 正式生产启动路径（真实 Configuration DTO 驱动的
`storage_service.main.serve` 子进程）：

- 阶段 A：旧实例安全停机（I/O 终结、未确认不提交、超时不宣布安全）。
- 阶段 B：完整备份 + 隔离恢复到独立空白 TDengine（STAGED_NOT_ACTIVATED）。
- 阶段 C：离线发布 `instance_recovery_install`（PREPARING→READY 纪律）。
- 阶段 D：正式 Storage 从恢复目录启动（启动守卫、历史绑定保留、重启可用）。
- 阶段 E：Kafka 有序重放（同 ts 异值 1500→1600、同内容幂等、Offset 可信、
  恢复窗口查询 UNAVAILABLE、完成后查询恢复、SQL/RPC/Offset/归档一致）。
- 阶段 F：中断与回退（失败隔离、不误认部分历史、可弃用目标重来）。

taosdump/挂载命名空间缺失按 NOT_RUN 跳过。
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import closing, suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest
from aiokafka import AIOKafkaProducer, TopicPartition
from aiokafka.structs import OffsetAndMetadata

from configuration_service.infrastructure.adapters.inbound.server import ConfigurationRpcService
from contracts import common_pb2_grpc, storage_service_pb2_grpc
from contracts import configuration_pb2_grpc as config_rpc
from core.configuration.semantic_archive import SemanticBinding, SemanticBindingArchive
from core.configuration.semantic_identity import (
    device_config_identity,
    point_table_identity,
)
from core.domain.kafka_wire import WideDataLevel
from storage_service.application.config import BackupConfig
from storage_service.application.ingestion_contract import KafkaRecord
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.adapters.outbound.tdengine_backup import NativeTDengineBackup
from storage_service.infrastructure.identity_archive import migrate_identity_archive
from storage_service.infrastructure.instance_ledger_backup import backup_instance_ledger
from storage_service.infrastructure.instance_recovery_install import install_offline_recovery
from storage_service.infrastructure.instance_recovery_preflight import (
    observe_kafka_checkpoint,
    write_kafka_checkpoint,
)
from storage_service.infrastructure.instance_recovery_stage import stage_recovery
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver
from tests.fixtures.services import r5_stack
from tests.fixtures.services.r5_stack import R5Stack
from tests.storage_service.config_factory import build_storage_config
from tests.support.kafka_wire import (
    binary_record,
    build_record,
    encode_record,
    point_entry,
)

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.kafka,
    pytest.mark.fault_injection,
    pytest.mark.recovery,
]

_ROOT = Path(__file__).resolve().parents[3]
_SEED = _ROOT / "deploy" / "windhub_configuration.sqlite3"
_ADMIN_TOKEN = "admin-token-for-offline-recovery-tests-0001"
_CLI_TOKEN = "storage-cli-token-for-offline-recovery-0001"
_CURSOR_SECRET = "storage-cursor-secret-0000000000000000"
_FARM = "simulation"  # Seed dev_farm 既有且 enabled=1 的场站
_DEVICE = "wtg-chain-01"
_TS = "2026-12-09 10:00:00.000000"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module", autouse=True)
def namespace(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """仅在独立、私有挂载命名空间中覆盖 hosts，绝不改宿主解析。"""
    from tests.support.qualification_preflight import mount_issues

    issues = mount_issues()
    if issues:
        pytest.skip("NOT_RUN: " + ", ".join(issues))
    hosts = tmp_path_factory.mktemp("storage-dns") / "hosts"
    hosts.write_text("127.0.0.1 configuration localhost\n")
    mount = subprocess.run(
        ["mount", "--bind", str(hosts), "/etc/hosts"], capture_output=True, text=True, timeout=20
    )
    if mount.returncode != 0:
        pytest.skip(f"NOT_RUN: private hosts mount unavailable: {mount.stderr.strip()}")
    try:
        assert socket.gethostbyname("configuration") == "127.0.0.1"
        yield hosts
    finally:
        subprocess.run(["umount", "/etc/hosts"], check=True, timeout=20)


@pytest.fixture(autouse=True)
def local_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """仅在本用例内使用 R5 实例凭据，不影响后续外部实例探测。"""
    monkeypatch.setenv("WIND_HUB_TDENGINE_USER", "root")
    monkeypatch.setenv("WIND_HUB_TDENGINE_PASSWORD", "taosdata")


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


@pytest.fixture
def target() -> Iterator[_Target]:
    if not r5_stack.docker_available():
        pytest.skip("NOT_RUN: docker daemon unavailable")
    port = _free_port()
    container = f"stage-b-chain-{uuid4().hex[:8]}"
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
    container_id = created.stdout.strip()
    try:
        deadline = time.monotonic() + 90
        import taosws

        last: Exception | None = None
        while time.monotonic() < deadline:
            try:
                connection = taosws.connect(
                    user="root",
                    password="taosdata",
                    host="127.0.0.1",
                    port=port,
                    read_timeout="5s",
                )
                try:
                    version = list(connection.query("SELECT SERVER_VERSION()"))
                finally:
                    connection.close()
                break
            except Exception as exc:  # noqa: BLE001
                last = exc
                time.sleep(1.0)
        else:
            pytest.skip(f"NOT_RUN: isolated TDengine target not ready: {last}")
        assert str(version[0][0]) == "3.3.6.13"
        yield _Target(container_id, "127.0.0.1", port)
    finally:
        subprocess.run(
            ["docker", "rm", "-f", "-v", container_id], capture_output=True, timeout=60, check=True
        )


# ---------------------------------------------------------------------------
# 真实 Configuration（Seed 副本 + 生产 ConfigurationRpcService）
# ---------------------------------------------------------------------------


def _isolated_seed(output: Path) -> Path:
    result = subprocess.run(
        [
            sys.executable,
            str(_ROOT / "scripts" / "rehearse_configuration_schema.py"),
            "--source",
            str(_SEED),
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return output


def _configure_seed(
    database: Path,
    *,
    data_root: Path,
    kafka_servers: str,
    kafka_topic: str,
    kafka_group: str,
    tdengine_host: str,
    tdengine_port: int,
    grpc_port: int,
    farms: tuple[str, ...],
) -> None:
    """测试数据级供给（不动 Schema/契约）：把 Storage 登记指向本轮真实环境。"""
    connection = __import__("sqlite3").connect(database)
    try:
        connection.execute(
            "UPDATE serv_storage SET tdengine_hostname=?, tdengine_port=?, "
            "kafka_group_id=?, cache_directory=?, port=?, bind_host='127.0.0.1' "
            "WHERE id='storage-main'",
            (tdengine_host, tdengine_port, kafka_group, str(data_root), grpc_port),
        )
        connection.execute(
            "UPDATE inst_sink_ext_kafka SET bootstrap_servers=?, topic=?, partitions=1 "
            "WHERE sink_id='history_kafka'",
            (json.dumps([kafka_servers]), kafka_topic),
        )
        # 临时栈端口由系统分配，模块端点及其登记必须在同一事务中一致。
        kafka_host, kafka_port = kafka_servers.rsplit(":", 1)
        bindings = connection.execute(
            "DELETE FROM inst_dependency WHERE sink_id='history_kafka' "
            "OR storage_id='storage-main' "
            "RETURNING infrastructure_id,sink_id,storage_id"
        ).fetchall()
        assert len(bindings) == 2
        connection.executemany(
            "UPDATE inst_infrastructure SET alias=?,port=? WHERE id=?",
            [(kafka_host, int(kafka_port), "kafka"), (tdengine_host, tdengine_port, "tdengine")],
        )
        connection.executemany(
            "INSERT INTO inst_dependency(infrastructure_id,sink_id,storage_id) VALUES(?,?,?)",
            bindings,
        )
        assert not connection.execute("SELECT 1 FROM infrastructure_conflict").fetchone()
        connection.execute("DELETE FROM serv_storage_farm")
        for farm in farms:
            connection.execute(
                "INSERT INTO serv_storage_farm (storage_id, farm_id) VALUES (?, ?)",
                ("storage-main", farm),
            )
        connection.commit()
    finally:
        connection.close()


class _ConfigService:
    def __init__(self, database: Path) -> None:
        from concurrent.futures import ThreadPoolExecutor

        self._executor = ThreadPoolExecutor(max_workers=4)
        self._server = grpc.server(self._executor)
        config_rpc.add_ConfigurationServiceServicer_to_server(
            ConfigurationRpcService(database, _ADMIN_TOKEN), self._server
        )
        self.port = self._server.add_insecure_port("127.0.0.1:0")
        assert self.port > 0
        self._server.start()

    def stop(self) -> None:
        self._server.stop(grace=0).wait(timeout=10)
        self._executor.shutdown(wait=False)


# ---------------------------------------------------------------------------
# 真实 Storage 进程（storage_service.main.serve）与 RPC 客户端
# ---------------------------------------------------------------------------


class _StorageProcess:
    def __init__(self, popen: subprocess.Popen[str], grpc_port: int, log_path: Path) -> None:
        self.popen = popen
        self.grpc_port = grpc_port
        self.log_path = log_path

    def log_tail(self) -> str:
        try:
            return self.log_path.read_text(errors="replace")[-800:]
        except OSError:
            return "<no log>"

    def stop(self, *, timeout: float = 30.0) -> int:
        self.popen.send_signal(signal.SIGTERM)
        try:
            return self.popen.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.popen.kill()
            self.popen.wait(timeout=10)
            raise AssertionError("Storage did not stop within the drain timeout") from None

    def crash(self) -> int:
        self.popen.kill()
        return self.popen.wait(timeout=30)


def _start_storage(
    *,
    config_port: int,
    grpc_port: int,
    log_path: Path,
    replay_gate: tuple[Path, str] | None = None,
) -> _StorageProcess:
    env = {
        **os.environ,
        "SERVICE_ID": "storage-main",
        "CONFIGURATION_ENDPOINT": f"configuration:{config_port}",
        "WIND_HUB_STORAGE_CURSOR_SECRET": _CURSOR_SECRET,
        "WIND_HUB_STORAGE_CLI_TOKEN": _CLI_TOKEN,
        "WIND_HUB_STORAGE_OPERATOR_TOKEN": _CLI_TOKEN,
        "TDENGINE_PASSWORD": "taosdata",
        "WIND_HUB_TDENGINE_USER": "root",
        # gRPC 默认 c-ares 不读 /etc/hosts；native 解析器支撑
        # CONFIGURATION_ENDPOINT=configuration:<port> 的真实启动契约。
        "GRPC_DNS_RESOLVER": "native",
    }
    args = [sys.executable, "-m", "storage_service.main"]
    if replay_gate:
        gate, topic = replay_gate
        args = [sys.executable, "-m", "tests.support.storage_replay_gate", str(gate), topic]
    log = log_path.open("wb")
    popen = subprocess.Popen(
        args,
        stdout=log,
        stderr=subprocess.STDOUT,
        env=env,
    )
    return _StorageProcess(popen, grpc_port, log_path)


def _storage_channel(port: int) -> grpc.Channel:
    return grpc.insecure_channel(f"127.0.0.1:{port}")


def _metadata() -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {_CLI_TOKEN}"),)


def _wait_serving(process: _StorageProcess, deadline_seconds: float = 45.0) -> None:
    deadline = time.monotonic() + deadline_seconds
    last: Exception | None = None
    while time.monotonic() < deadline:
        if process.popen.poll() is not None:
            raise AssertionError(
                f"Storage exited early with rc={process.popen.returncode}:\n{process.log_tail()}"
            )
        try:
            with closing(_storage_channel(process.grpc_port)) as channel:
                stub = common_pb2_grpc.CommonServiceStub(channel)
                stub.GetServiceStatus(_status_request(), metadata=_metadata(), timeout=3)
            return
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.5)
    raise AssertionError(f"Storage RPC did not become ready: {last}")


def _replay_status(port: int) -> tuple[str, bool]:
    from contracts import storage_service_pb2 as pb

    with closing(_storage_channel(port)) as channel:
        stats = storage_service_pb2_grpc.StorageServiceStub(channel).GetStorageStats(
            pb.GetStorageStatsRequest(), metadata=_metadata(), timeout=5
        )
        return stats.service_state, stats.replay_in_progress


def _status_request() -> Any:
    from contracts import common_pb2

    return common_pb2.Empty()


def _query_samples(
    process: _StorageProcess,
    *,
    device_id: str,
    point_ids: tuple[str, ...],
    start_us: int,
    end_us: int,
    farm: str = _FARM,
    point_table_id: str = "",
    device_type: str = "wind_turbine",
) -> tuple[str, Any]:
    """返回 (类别, 行列表)：行 = (sample_time_us, {point_id: 标量|None})。"""
    from google.protobuf.timestamp_pb2 import Timestamp

    from contracts import storage_service_pb2 as pb

    def stamp(micros: int) -> Timestamp:
        return Timestamp(seconds=micros // 1_000_000, nanos=(micros % 1_000_000) * 1000)

    request = pb.QuerySamplesRequest(
        filter=pb.StorageFilter(
            wind_farm_id=farm,
            device_type=device_type,
            device_ids=[device_id],
            point_table_id=point_table_id,
            data_level=pb.StorageDataLevel.STORAGE_DATA_LEVEL_PROTOCOL,
            point_ids=list(point_ids),
            start_time=stamp(start_us),
            end_time=stamp(end_us),
        ),
        page_size=1000,
    )
    try:
        rows: list[tuple[int, dict[str, Any]]] = []
        with closing(_storage_channel(process.grpc_port)) as channel:
            stub = storage_service_pb2_grpc.StorageServiceStub(channel)
            token = ""
            while True:
                request.page_token = token
                page = stub.QuerySamples(request, metadata=_metadata(), timeout=15)
                for group in page.groups:
                    for row in group.rows:
                        ts_us = row.sample_time.seconds * 1_000_000 + row.sample_time.nanos // 1000
                        values: dict[str, Any] = {}
                        for column, value in zip(group.columns, row.values, strict=True):
                            kind = value.WhichOneof("value") or ""
                            values[column.point_id] = None if not kind else getattr(value, kind)
                        rows.append((ts_us, values))
                if page.complete or not page.next_page_token:
                    break
                token = page.next_page_token
        return "ok", rows
    except grpc.RpcError as exc:
        details = exc.details() or ""
        if exc.code() == grpc.StatusCode.UNAVAILABLE and "replay" in details.lower():
            return "unavailable", exc
        if exc.code() == grpc.StatusCode.UNAVAILABLE:
            return "starting", exc  # 服务未绑定端口（连接拒绝），非查询隔离
        return "error", exc


# ---------------------------------------------------------------------------
# 合成历史身份（modbus 协议，真实解析器可重建列）
# ---------------------------------------------------------------------------


def _point_table(suffix: str) -> Any:
    from contracts import configuration_pb2 as configuration_pb

    table = configuration_pb.RuntimePointTable(table_name=f"chain_pt_{suffix}", protocol="modbus")
    for index in range(3):
        table.points.add(
            point_name=f"p{index}",
            protocol="modbus",
            raw_dtype="float64",
            dtype="float64",
        )
    return table


def _device(table: Any, suffix: str) -> Any:
    from contracts import configuration_pb2 as configuration_pb

    return configuration_pb.RuntimeDevice(
        device_id=_DEVICE,
        farm_id=_FARM,
        protocol=table.protocol,
        point_table_name=table.table_name,
        device_type="wind_turbine",
    )


def _iso_us(text: str) -> int:
    parsed = datetime.strptime(text, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=UTC)
    return int(parsed.timestamp() * 1_000_000)


def _pin_delivery(store: MetadataStore, device: Any, table: Any, task: str = "task") -> None:
    from contracts import configuration_pb2 as pb

    name = task + "-" + device_config_identity(device, table)
    definition = pb.FrozenDelivery(
        delivery_id=name,
        collector_id="collector",
        collector_task_id=task,
        point_group="all",
        source_point_group="all",
        data_level="protocol",
        farm_id=device.farm_id,
        devices=[device],
        point_table=table,
        interval_ms=100,
        sampling_multiplier=1,
        sink_id="history_kafka",
    )
    store.register_deliveries({name: definition.SerializeToString(deterministic=True)})


def _wire_record(
    *,
    table: Any,
    device: Any,
    device_config_id: str,
    task_id: str = "task",
    offset: int,
    values: tuple[float | None, float | None, float | None],
    ts_text: str = "2026-12-09T10:00:00Z",
) -> KafkaRecord:
    entries = []
    for index, value in enumerate(values):
        name = f"p{index}"
        entries.append(
            point_entry(name, value, quality="not_collected" if value is None else "good")
        )
    payload = build_record(
        entries,
        wind_farm_id=device.farm_id,
        collector_id="collector",
        task_id=task_id,
        device_id=device.device_id,
        device_type=device.device_type,
        device_config_id=device_config_id,
        point_table_id=point_table_identity(table),
        data_level=WideDataLevel.PROTOCOL.value,
        sample_time=ts_text,
        publish_time="2026-12-09T10:00:01Z",
    )
    payload["delivery_id"] = task_id + "-" + device_config_id
    return KafkaRecord(
        topic="WILL_BE_REPLACED",
        partition=0,
        offset=offset,
        key=None,
        value=encode_record(payload),
    )


async def _produce(bootstrap: str, topic: str, records: list[KafkaRecord]) -> None:
    producer = AIOKafkaProducer(bootstrap_servers=bootstrap)
    await producer.start()
    try:
        for record in records:
            await producer.send_and_wait(
                topic, record.value, partition=record.partition, key=record.key
            )
    finally:
        await producer.stop()


async def _commit(bootstrap: str, group: str, topic: str, offset: int) -> None:
    from aiokafka import AIOKafkaConsumer

    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap, group_id=group, enable_auto_commit=False
    )
    await consumer.start()
    try:
        tp = TopicPartition(topic, 0)
        consumer.assign([tp])
        await consumer.commit({tp: OffsetAndMetadata(offset, "")})
    finally:
        await consumer.stop()


async def _read_committed(bootstrap: str, group: str, topic: str) -> int | None:
    from aiokafka import AIOKafkaConsumer

    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap, group_id=group, enable_auto_commit=False
    )
    await consumer.start()
    try:
        value = await consumer.committed(TopicPartition(topic, 0))
        return None if value is None else int(value)
    finally:
        await consumer.stop()


# ---------------------------------------------------------------------------
# 链路准备：旧实例（真实启动）历史 → 备份 → Stage
# ---------------------------------------------------------------------------


class _Chain:
    def __init__(self, **kwargs: Any) -> None:
        self.__dict__.update(kwargs)


async def _prepare_chain(
    stack: R5Stack,
    target: _Target,
    volume: dict[str, Any],
    tmp_path: Path,
    namespace: Path,
) -> _Chain:
    assert shutil.which("taosdump") is not None, "NOT_RUN: host taosdump utility unavailable"
    suffix = uuid4().hex[:8]
    topic = f"chain-{suffix}"
    group = f"grp-chain-{suffix}"
    old_root = tmp_path / "old-instance"
    old_root.mkdir(mode=0o700)
    volume["provision"](old_root)  # 旧实例身份归档独立持久卷
    table = _point_table(suffix)
    device = _device(table, suffix)
    config_id = device_config_identity(device, table)
    table_id = point_table_identity(table)

    # 旧实例预置：历史语义绑定（文件 + 账本登记），等价上一化身遗留。
    archive = SemanticBindingArchive(old_root / "semantic-bindings")
    archive.pin(device, table)
    metadata = MetadataStore(old_root / "storage_metadata.sqlite3")
    metadata.open()
    try:
        metadata.register_semantic_binding(
            SemanticBinding(
                device=device,
                point_table=table,
                device_config_id=config_id,
                point_table_id=table_id,
            )
        )
        _pin_delivery(metadata, device, table)
        _pin_delivery(metadata, device, table, "initial")
    finally:
        metadata.close()

    # 真实 Configuration：Seed 副本供给本轮端点/目录/场站。
    grpc_port = _free_port()
    config_port = _free_port()
    seed_copy = tmp_path / "configuration.sqlite3"
    _isolated_seed(seed_copy)
    source_host, source_port = stack.tdengine_rest.split(":")
    _configure_seed(
        seed_copy,
        data_root=old_root,
        kafka_servers=stack.kafka,
        kafka_topic=topic,
        kafka_group=group,
        tdengine_host=source_host,
        tdengine_port=int(source_port),
        grpc_port=grpc_port,
        farms=(_FARM,),
    )
    config_service = _ConfigService(seed_copy)

    # ---- 阶段 A：旧实例真实消费 + 安全停机 ----
    old_process = _start_storage(
        config_port=config_service.port,
        grpc_port=grpc_port,
        log_path=tmp_path / "old-storage.log",
    )
    try:
        _wait_serving(old_process)
        record0 = _wire_record(
            table=table,
            device=device,
            device_config_id=config_id,
            task_id="initial",
            offset=0,
            values=(1500.0, 1.0, 2.0),
        )
        record0 = KafkaRecord(
            topic=topic, partition=0, offset=0, key=record0.key, value=record0.value
        )
        await _produce(stack.kafka, topic, [record0])
        deadline = time.monotonic() + 60
        while await _read_committed(stack.kafka, group, topic) != 1:
            assert time.monotonic() < deadline, "old instance did not consume record0"
            await asyncio.sleep(0.5)
    finally:
        shutdown_started = time.monotonic()
        drain_rc = old_process.stop()
        drained = time.monotonic()
    assert drain_rc == 0, "旧实例必须干净退出（无未处理故障）"
    # 停机后没有残余写入任务：行集在停机后保持稳定。
    import taosws

    schema = WideSchema.build(
        point_table_id=table_id,
        data_level=WideDataLevel.PROTOCOL,
        points=tuple(PhysicalPoint(f"p{i}", "DOUBLE") for i in range(3)),
        max_row_bytes=65536,
    )
    qualified = f"{WideSchema.database_name(_FARM)}.{schema.subtable_name(device.device_id)}"
    connection = taosws.connect(
        user="root",
        password="taosdata",
        host=source_host,
        port=int(source_port),
        read_timeout="10s",
    )
    try:
        column0 = schema.columns[0].column_name
        rows = [
            list(row)
            for row in connection.query(f"SELECT ts,{column0} FROM {qualified} ORDER BY ts")
        ]
    finally:
        connection.close()
    assert len(rows) == 1 and float(rows[0][1]) == 1500.0, rows

    # 备份前推进尾部（off1=1600 同 ts、off2=off1 同内容幂等副本），恢复边界=committed 1。
    record1 = _wire_record(
        table=table,
        device=device,
        device_config_id=config_id,
        offset=1,
        values=(1600.0, 1.0, 2.0),
    )
    record2 = _wire_record(
        table=table,
        device=device,
        device_config_id=config_id,
        offset=2,
        values=(1600.0, 1.0, 2.0),
    )
    tail = [
        KafkaRecord(topic=topic, partition=0, offset=o, key=r.key, value=r.value)
        for o, r in ((1, record1), (2, record2))
    ]
    # 额外 1000 条独立 ts 积压：保证恢复窗口足够长以观测查询隔离。
    burst: list[KafkaRecord] = []
    for index in range(3000):
        record = _wire_record(
            table=table,
            device=device,
            device_config_id=config_id,
            offset=3 + index,
            values=(float(index), 0.5, 0.25),
            ts_text=f"2026-12-09T10:00:00.{1000 + index:06d}Z",
        )
        burst.append(
            KafkaRecord(
                topic=topic, partition=0, offset=3 + index, key=record.key, value=record.value
            )
        )
    await _produce(stack.kafka, topic, tail + burst)
    committed_before = await _read_committed(stack.kafka, group, topic)
    assert committed_before == 1, "未确认尾部必须留在 Kafka（不提交）"

    # ---- 阶段 B：离线备份 + 隔离恢复 ----
    migrate_identity_archive(old_root / "storage_metadata.sqlite3", batch_size=500)
    ledger_root = tmp_path / "ledger-root"
    ledger_root.mkdir()
    ledger_artifact = ledger_root / "artifact"
    backup_instance_ledger(old_root / "storage_metadata.sqlite3", ledger_artifact)
    backup_config_root = tmp_path / "backup-config"
    backup_config_root.mkdir()
    base = build_storage_config()
    tdengine = base.tdengine.model_copy(update={"endpoint": stack.tdengine_rest})
    backup_config = base.model_copy(
        update={
            "tdengine": tdengine,
            "allowed_wind_farms": [_FARM],
            "backup": BackupConfig(
                enabled=True,
                root=tmp_path / "backups",
                max_jobs=1,
                max_bytes=53687091200,
                timeout_s=120,
            ),
        }
    )
    metadata = MetadataStore(old_root / "storage_metadata.sqlite3")
    metadata.open()
    try:
        task_id = uuid4().hex
        _, size, digest = await NativeTDengineBackup(
            config=backup_config, metadata=metadata, archive=archive
        ).backup(task_id=task_id, wind_farm_id=_FARM)
        assert size > 0 and len(digest) == 64
    finally:
        metadata.close()
    farm_archive = tmp_path / "backups" / task_id

    checkpoint_path = tmp_path / "kafka-checkpoint.json"
    evidence = await observe_kafka_checkpoint(
        bootstrap_servers=stack.kafka, group_id=group, topics=[topic]
    )
    write_kafka_checkpoint(checkpoint_path, evidence)
    entries = {(e["topic"], e["partition"]): e for e in evidence["partitions"]}
    assert entries[(topic, 0)]["committed_next_offset"] == 1
    assert entries[(topic, 0)]["end_offset"] == 3003

    stage_root = tmp_path / "stage-root"
    staged = await stage_recovery(
        instance_ledger=ledger_artifact,
        farm_archives={_FARM: farm_archive},
        kafka_checkpoint=checkpoint_path,
        expected_group_id=group,
        kafka_bootstrap=stack.kafka,
        stage_root=stage_root,
        target_host=target.host,
        target_port=target.port,
        target_user="root",
        target_password="taosdata",
    )
    assert staged["result"] == "STAGED_NOT_ACTIVATED"
    return _Chain(
        shutdown_started=shutdown_started,
        drained=drained,
        staged_at=time.monotonic(),
        suffix=suffix,
        topic=topic,
        group=group,
        table=table,
        device=device,
        config_id=config_id,
        table_id=table_id,
        old_root=old_root,
        ledger_artifact=ledger_artifact,
        farm_archive=farm_archive,
        checkpoint=checkpoint_path,
        stage_root=stage_root,
        config_service=config_service,
        config_port=config_port,
        tmp_path=tmp_path,
        source_rows=rows,
        record_values=(1500.0, 1600.0),
    )


# ---------------------------------------------------------------------------
# 阶段 C-E 主链：离线发布 → 正式启动 → 有序重放与查询恢复
# ---------------------------------------------------------------------------


@pytest.fixture
def chain_workspace(tmp_path: Path, volume: dict[str, Any]) -> Path:
    """pytest 临时区可能与归档同盘，此时使用已通过挂载预检的元数据卷。"""
    if tmp_path.stat().st_dev != volume["volume_root"].stat().st_dev:
        return tmp_path
    workspace = Path(volume["meta_root"]) / "recovery"
    workspace.mkdir(mode=0o700)
    return workspace


async def test_full_offline_recovery_chain_a_to_e(
    stack: R5Stack,
    target: _Target,
    volume: dict[str, Any],
    chain_workspace: Path,
    namespace: Path,
) -> None:
    """完整停机恢复：A 停机→B 恢复→C 发布→D 启动→E 重放/查询（§8 全表）。"""
    tmp_path = chain_workspace
    chain = await _prepare_chain(stack, target, volume, tmp_path, namespace)
    config_service: _ConfigService = chain.config_service
    try:
        # ---- 阶段 C：离线发布 ----
        data_root = tmp_path / "installed-root"
        data_root.mkdir(mode=0o700)
        volume["provision"](data_root)  # 身份归档独立持久卷
        assert {entry.name for entry in data_root.iterdir()} == {"identity_archive"}
        result = await install_offline_recovery(
            stage_root=chain.stage_root,
            data_root=data_root,
            instance_ledger=chain.ledger_artifact,
            farm_archives={_FARM: chain.farm_archive},
            kafka_checkpoint=chain.checkpoint,
            kafka_bootstrap=stack.kafka,
            expected_group_id=chain.group,
            target_host=target.host,
            target_port=target.port,
            tdengine_user="root",
            tdengine_password="taosdata",
            runtime_tdengine_endpoint=f"{target.host}:{target.port}",
        )
        installed_at = time.monotonic()
        assert result["result"] == "OFFLINE_FILES_READY"
        assert result["service_started"] is False
        assert result["kafka_offsets_modified"] is False
        assert (data_root / "recovery_state").read_bytes() == b"READY\n"
        assert (data_root / "storage_metadata.sqlite3").is_file()
        assert (data_root / "identity_archive" / "records.sqlite3").is_file()
        assert (data_root / "recovery_target_endpoint").read_text(
            encoding="utf-8"
        ) == f"{target.host}:{target.port}"
        semantic_files = {item.name for item in (data_root / "semantic-bindings").iterdir()}
        assert f"{chain.config_id}.binding" in semantic_files
        # 发布不改 Kafka Offset。
        assert await _read_committed(stack.kafka, chain.group, chain.topic) == 1

        # ---- 阶段 D：正式 Storage 从恢复目录启动 ----
        grpc_port = _free_port()
        _configure_seed(
            chain.tmp_path / "configuration.sqlite3",
            data_root=data_root,
            kafka_servers=stack.kafka,
            kafka_topic=chain.topic,
            kafka_group=chain.group,
            tdengine_host=target.host,
            tdengine_port=target.port,
            grpc_port=grpc_port,
            farms=(_FARM,),
        )
        # 重启同一 Configuration 服务以读取新参数。
        config_service.stop()
        config_service = _ConfigService(chain.tmp_path / "configuration.sqlite3")
        restart_started = time.monotonic()
        gate = tmp_path / "replay-gate"
        gate.mkdir(mode=0o700)
        new_process = _start_storage(
            replay_gate=(gate, chain.topic),
            config_port=config_service.port,
            grpc_port=grpc_port,
            log_path=tmp_path / "recovered-storage.log",
        )
        try:
            # 仅延迟第一批处理。用真实目标和已提交位置证明查询落在重放窗口内。
            start_us = _iso_us("2026-12-09 09:59:00.000000")
            end_us = _iso_us("2026-12-09 10:01:00.000000")
            try:
                _wait_serving(new_process)
                async with asyncio.timeout(25):
                    while not (gate / "target").exists():
                        assert new_process.popen.poll() is None, new_process.log_tail()
                        await asyncio.sleep(0.01)
                target_offset = int((gate / "target").read_text(encoding="ascii"))
                before = await _read_committed(stack.kafka, chain.group, chain.topic)
                assert before == 1 and target_offset == 3003
                assert _replay_status(grpc_port) == ("REPLAYING", True)
                category, payload = _query_samples(
                    new_process,
                    device_id=chain.device.device_id,
                    point_ids=("p0", "p1", "p2"),
                    start_us=start_us,
                    end_us=end_us,
                    point_table_id=chain.table_id,
                )
                first_unavailable = time.monotonic()
                assert category == "unavailable", payload
                assert await _read_committed(stack.kafka, chain.group, chain.topic) == before
                assert _replay_status(grpc_port) == ("REPLAYING", True)
            finally:
                (gate / "release").touch()
            released = time.monotonic()
            async with asyncio.timeout(120):
                while await _read_committed(stack.kafka, chain.group, chain.topic) != target_offset:
                    await asyncio.sleep(0.1)

            # ---- 阶段 E：有序重放与最终一致性（恢复完成→查询恢复）----
            category, page = "unavailable", None
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                category, page = _query_samples(
                    new_process,
                    device_id=chain.device.device_id,
                    point_ids=("p0", "p1", "p2"),
                    start_us=start_us,
                    end_us=end_us,
                    point_table_id=chain.table_id,
                )
                if category == "ok":
                    break
                await asyncio.sleep(0.3)
            assert category == "ok", page
            assert _replay_status(grpc_port) == ("READY", False)
            rows = list(page)
            # 同 ts 同设备：off1(1500@历史)→off1'（1600 后到）最终 1600；+幂等副本不改。
            ts_rows = [
                (ts, row_values)
                for ts, row_values in rows
                if abs(ts - _iso_us("2026-12-09 10:00:00.000000")) <= 1
            ]
            assert len(ts_rows) == 1, f"同 ts 不得产生多行: {len(ts_rows)}"
            assert float(ts_rows[0][1]["p0"]) == 1600.0, ts_rows
            base_us = _iso_us("2026-12-09 10:00:00.000000")
            expected = {base_us: {"p0": 1600.0, "p1": 1.0, "p2": 2.0}}
            for index in range(3000):
                expected[base_us + 1000 + index] = {"p0": float(index), "p1": 0.5, "p2": 0.25}
            assert len(rows) == len(expected) and dict(rows) == expected
            verified = time.monotonic()
            # 计划停机至完整读回含测试造数，不能代替非计划故障检测时间。
            assert chain.shutdown_started <= chain.drained <= chain.staged_at <= installed_at
            assert installed_at <= restart_started <= first_unavailable <= verified
            print(
                "STORAGE_REPLAY_MEASURED",
                {
                    "shutdown_to_drain_s": chain.drained - chain.shutdown_started,
                    "drain_to_staged_s": chain.staged_at - chain.drained,
                    "staged_to_installed_s": installed_at - chain.staged_at,
                    "installed_to_start_s": restart_started - installed_at,
                    "shutdown_to_verified_s": verified - chain.shutdown_started,
                    "start_to_unavailable_s": first_unavailable - restart_started,
                    "unavailable_to_release_s": released - first_unavailable,
                    "release_to_verified_s": verified - released,
                    "controlled_replay": True,
                    "start_to_verified_s": verified - restart_started,
                },
            )

            # 同内容重复消费幂等：重发 off1 同 record_id/内容。
            replay_copy = _wire_record(
                table=chain.table,
                device=chain.device,
                device_config_id=chain.config_id,
                offset=3003,
                values=(1600.0, 1.0, 2.0),
            )
            await _produce(
                stack.kafka,
                chain.topic,
                [
                    KafkaRecord(
                        topic=chain.topic,
                        partition=0,
                        offset=3003,
                        key=replay_copy.key,
                        value=replay_copy.value,
                    )
                ],
            )
            deadline = time.monotonic() + 60
            while await _read_committed(stack.kafka, chain.group, chain.topic) != 3004:
                assert time.monotonic() < deadline
                await asyncio.sleep(0.3)
            category, page = "unavailable", None
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                category, page = _query_samples(
                    new_process,
                    device_id=chain.device.device_id,
                    point_ids=("p0",),
                    start_us=start_us,
                    end_us=end_us,
                    point_table_id=chain.table_id,
                )
                if category == "ok":
                    break
                await asyncio.sleep(0.3)
            assert category == "ok"
            ts_rows = [
                (ts, row_values)
                for ts, row_values in page
                if abs(ts - _iso_us("2026-12-09 10:00:00.000000")) <= 1
            ]
            assert len(ts_rows) == 1
            assert float(ts_rows[0][1]["p0"]) == 1600.0
        finally:
            shutdown_rc = new_process.stop()
        assert shutdown_rc == 0

        # 同设备、同表名、同时间戳，不同点表语义和数值。只在实例退出后追加绑定。
        directory = data_root / "semantic-bindings"
        original = directory / f"{chain.config_id}.binding"
        frozen = original.read_bytes()
        revised = _point_table(chain.suffix)
        revised.points[0].business_point_name = "revised_active_power"
        revised_id = point_table_identity(revised)
        revised_config = device_config_identity(chain.device, revised)
        assert revised_id != chain.table_id and revised_config != chain.config_id
        with MetadataStore(data_root / "storage_metadata.sqlite3") as store:
            resolver = CurrentStorageResolver(directory, store)
            resolver.pin_current((chain.device,), (revised,), frozenset({_FARM}))
            _pin_delivery(store, chain.device, revised)
            assert resolver.archive.load_device(revised_config).point_table == revised
            assert original.read_bytes() == frozen

        revised_record = _wire_record(
            table=revised,
            device=chain.device,
            device_config_id=revised_config,
            offset=3004,
            values=(2300.0, 31.0, 32.0),
        )
        await _produce(stack.kafka, chain.topic, [revised_record])
        revised_rows = [(base_us, {"p0": 2300.0, "p1": 31.0, "p2": 32.0})]
        for number in (2, 3):
            restarted = _start_storage(
                config_port=config_service.port,
                grpc_port=grpc_port,
                log_path=tmp_path / f"recovered-storage-{number}.log",
            )
            try:
                _wait_serving(restarted)
                deadline = time.monotonic() + 60
                while await _read_committed(stack.kafka, chain.group, chain.topic) != 3005:
                    assert time.monotonic() < deadline, "revised record not committed"
                    await asyncio.sleep(0.3)
                for table_id, reference in ((chain.table_id, rows), (revised_id, revised_rows)):
                    deadline = time.monotonic() + 60
                    while True:
                        category, page = _query_samples(
                            restarted,
                            device_id=chain.device.device_id,
                            point_ids=("p0", "p1", "p2"),
                            start_us=start_us,
                            end_us=end_us,
                            point_table_id=table_id,
                        )
                        if category == "ok":
                            break
                        assert category in {"starting", "unavailable"}, page
                        assert time.monotonic() < deadline, table_id
                        await asyncio.sleep(0.3)
                    assert list(page) == reference, table_id
                assert original.read_bytes() == frozen
            finally:
                assert restarted.stop() == 0
    finally:
        config_service.stop()


# ---------------------------------------------------------------------------
# 阶段 D/F：启动守卫拒绝不完整或错配恢复目录
# ---------------------------------------------------------------------------


def test_startup_guard_rejects_incomplete_and_mismatched_roots(
    stack: R5Stack, tmp_path: Path, namespace: Path
) -> None:
    """PREPARING/异常标记/端点不符必须拒绝启动（§5.D/§5.F）。"""
    seed_copy = tmp_path / "configuration.sqlite3"
    _isolated_seed(seed_copy)
    grpc_port = _free_port()
    source_host, source_port = stack.tdengine_rest.split(":")
    for name, state, endpoint_text, expected in (
        ("preparing", b"PREPARING\n", f"{source_host}:{source_port}", "not published"),
        ("garbage", b"GARBAGE\n", f"{source_host}:{source_port}", "not published"),
        ("wrong-endpoint", b"READY\n", "127.0.0.1:1", "different TDengine"),
    ):
        data_root = tmp_path / f"root-{name}"
        data_root.mkdir(mode=0o700)
        (data_root / "recovery_state").write_bytes(state)
        (data_root / "recovery_target_endpoint").write_text(endpoint_text, encoding="utf-8")
        # 不完整根：即便元数据缺失也必须在守卫处拒绝。
        _configure_seed(
            seed_copy,
            data_root=data_root,
            kafka_servers=stack.kafka,
            kafka_topic="guard-topic",
            kafka_group="guard-group",
            tdengine_host=source_host,
            tdengine_port=int(source_port),
            grpc_port=grpc_port,
            farms=(_FARM,),
        )
        config_service = _ConfigService(seed_copy)
        try:
            process = _start_storage(
                config_port=config_service.port,
                grpc_port=grpc_port,
                log_path=tmp_path / f"guard-{name}.log",
            )
            rc = process.popen.wait(timeout=30)
            assert rc == 1, f"{name}: Storage 必须 fail-closed 退出, rc={rc}"
            log_text = (tmp_path / f"guard-{name}.log").read_text(errors="replace")
            assert expected in log_text, (name, log_text[-500:])
        finally:
            config_service.stop()


# ---------------------------------------------------------------------------
# 阶段 C/F：发布故障注入矩阵（失败绝不留下可启动的半套历史）
# ---------------------------------------------------------------------------


async def test_install_fault_matrix_never_publishes_partial_history(
    stack: R5Stack,
    target: _Target,
    volume: dict[str, Any],
    chain_workspace: Path,
    namespace: Path,
) -> None:
    """复制中断/篡改/目录冲突/卷丢失/位点漂移/目标失联/kill -9 全部拒绝（§5.C/§5.F）。"""
    tmp_path = chain_workspace
    chain = await _prepare_chain(stack, target, volume, tmp_path, namespace)
    chain.config_service.stop()
    base_kwargs: dict[str, Any] = {
        "stage_root": chain.stage_root,
        "instance_ledger": chain.ledger_artifact,
        "farm_archives": {_FARM: chain.farm_archive},
        "kafka_checkpoint": chain.checkpoint,
        "kafka_bootstrap": stack.kafka,
        "expected_group_id": chain.group,
        "target_host": target.host,
        "target_port": target.port,
        "tdengine_user": "root",
        "tdengine_password": "taosdata",
        "runtime_tdengine_endpoint": f"{target.host}:{target.port}",
    }

    def fresh_root(name: str) -> Path:
        root = tmp_path / f"fault-{name}"
        root.mkdir(mode=0o700)
        volume["provision"](root)
        return root

    async def attempt(name: str, **overrides: Any) -> Path:
        root = overrides.pop("data_root", None) or fresh_root(name)
        try:
            await install_offline_recovery(data_root=root, **base_kwargs, **overrides)
        except Exception:  # noqa: BLE001 - 断言拒绝
            state = root / "recovery_state"
            assert not state.exists() or state.read_bytes() == b"PREPARING\n", name
            return root
        raise AssertionError(f"{name}: install must reject")

    # 1. 复制中断（首个复制即失败）。
    import storage_service.infrastructure.instance_recovery_install as module

    injected_at: float | None = None

    def broken_copy(source: Any, destination: Any, *args: Any, **kwargs: Any) -> None:
        nonlocal injected_at
        injected_at = time.monotonic()
        raise OSError("injected copy interruption")

    real_copy = module.shutil.copyfileobj
    module.shutil.copyfileobj = broken_copy  # type: ignore[assignment]
    try:
        root = fresh_root("copy-interrupt")
        with pytest.raises(OSError, match="injected copy interruption"):
            await install_offline_recovery(data_root=root, **base_kwargs)
        detected_at = time.monotonic()
        assert injected_at is not None and detected_at >= injected_at
        print("STORAGE_COPY_FAULT_MEASURED", {"injection_to_error_s": detected_at - injected_at})
    finally:
        module.shutil.copyfileobj = real_copy  # type: ignore[assignment]
    assert (root / "recovery_state").read_bytes() == b"PREPARING\n"

    # 2. 文件篡改：stage 中的账本副本被改。
    ledger = chain.stage_root / "recovered_identity.sqlite3"
    original = ledger.read_bytes()
    ledger.write_bytes(original + b"TAMPER")
    try:
        await attempt("ledger-tamper")
    finally:
        ledger.write_bytes(original)

    # 3. 目录冲突：目标非空。
    conflict = tmp_path / "fault-conflict"
    conflict.mkdir(mode=0o700)
    (conflict / "stray.txt").write_text("occupied")
    await attempt("directory-conflict", data_root=conflict)

    # 4. 卷丢失：独立归档卷缺失（同设备子目录）。
    flat = tmp_path / "fault-novolume"
    flat.mkdir(mode=0o700)
    (flat / "identity_archive").mkdir(mode=0o700)
    await attempt("volume-lost", data_root=flat)

    # 5. Kafka 位点漂移：真实推进 Group 后发布必须拒绝。
    await _commit(stack.kafka, chain.group, chain.topic, 2)
    try:
        await attempt("kafka-drift")
    finally:
        await _commit(stack.kafka, chain.group, chain.topic, 1)

    # 6. 目标数据库失联：停掉隔离目标后拒绝发布。
    subprocess.run(["docker", "stop", target.container], capture_output=True, timeout=60)
    try:
        await attempt("target-down")
    finally:
        subprocess.run(["docker", "start", target.container], capture_output=True, timeout=60)
        time.sleep(5)

    # 7. kill -9 命中安装中途：慢复制窗口 + 真实强杀，残留必为 PREPARING。
    killer_root = fresh_root("kill9-midflight")
    slow_code = (
        "import asyncio,shutil,time,sys\n"
        "_orig = shutil.copyfileobj\n"
        "def _slow(a, b, *args, **kwargs):\n"
        "    time.sleep(0.6)\n"
        "    return _orig(a, b, *args, **kwargs)\n"
        "shutil.copyfileobj = _slow\n"
        f"sys.path.insert(0, {'src'!r})\n"
        "from pathlib import Path\n"
        "from storage_service.infrastructure.instance_recovery_install import "
        "install_offline_recovery\n"
        "asyncio.run(install_offline_recovery(\n"
        f"    stage_root=Path({str(chain.stage_root)!r}),\n"
        f"    data_root=Path({str(killer_root)!r}),\n"
        f"    instance_ledger=Path({str(chain.ledger_artifact)!r}),\n"
        f"    farm_archives={{{str(_FARM)!r}: Path({str(chain.farm_archive)!r})}},\n"
        f"    kafka_checkpoint=Path({str(chain.checkpoint)!r}),\n"
        f"    kafka_bootstrap={str(stack.kafka)!r},\n"
        f"    expected_group_id={str(chain.group)!r},\n"
        f"    target_host={str(target.host)!r}, target_port={target.port},\n"
        "    tdengine_user='root', tdengine_password='taosdata',\n"
        f"    runtime_tdengine_endpoint={str(f'{target.host}:{target.port}')!r},\n"
        "))\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-u", "-c", slow_code],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    time.sleep(1.0)  # 确保进入首个慢复制（PREPARING 已持久化）
    proc.kill()
    proc.wait(timeout=30)
    killed_state = killer_root / "recovery_state"
    assert killed_state.exists(), "安装中途强杀必须留下 PREPARING 围栏"
    assert killed_state.read_bytes() == b"PREPARING\n", killed_state.read_bytes()
    # 中断根不得具备完整历史（至少语义集/归档未齐）。
    assert not (killer_root / "recovery_target_endpoint").exists()

    # 弃用目标重新恢复（§5.F）：故障目标可整体废弃，新根可再次发布。
    await _commit(stack.kafka, chain.group, chain.topic, 1)
    fresh = fresh_root("retry-ok")
    outcome = await install_offline_recovery(data_root=fresh, **base_kwargs)
    assert outcome["result"] == "OFFLINE_FILES_READY"
    assert (fresh / "recovery_state").read_bytes() == b"READY\n"


# ---------------------------------------------------------------------------
# 阶段 A 补强：停机期间原生 I/O 挂起时不得宣布安全恢复
# ---------------------------------------------------------------------------


async def test_old_instance_drain_timeout_never_claims_safety(
    stack: R5Stack, volume: dict[str, Any], chain_workspace: Path, namespace: Path
) -> None:
    """TDengine 原生写挂起时停机：未确认记录不得提交、尾部留存 Kafka（§5.A）。"""
    tmp_path = chain_workspace
    suffix = uuid4().hex[:8]
    topic = f"drain-{suffix}"
    group = f"grp-drain-{suffix}"
    old_root = tmp_path / "drain-instance"
    old_root.mkdir(mode=0o700)
    volume["provision"](old_root)
    table = _point_table(suffix)
    device = _device(table, suffix)
    config_id = device_config_identity(device, table)
    archive = SemanticBindingArchive(old_root / "semantic-bindings")
    archive.pin(device, table)
    metadata = MetadataStore(old_root / "storage_metadata.sqlite3")
    metadata.open()
    try:
        metadata.register_semantic_binding(
            SemanticBinding(
                device=device,
                point_table=table,
                device_config_id=config_id,
                point_table_id=point_table_identity(table),
            )
        )
        _pin_delivery(metadata, device, table)
    finally:
        metadata.close()

    grpc_port = _free_port()
    seed_copy = tmp_path / "configuration.sqlite3"
    _isolated_seed(seed_copy)
    source_host, source_port = stack.tdengine_rest.split(":")
    _configure_seed(
        seed_copy,
        data_root=old_root,
        kafka_servers=stack.kafka,
        kafka_topic=topic,
        kafka_group=group,
        tdengine_host=source_host,
        tdengine_port=int(source_port),
        grpc_port=grpc_port,
        farms=(_FARM,),
    )
    config_service = _ConfigService(seed_copy)
    try:
        process = _start_storage(
            config_port=config_service.port,
            grpc_port=grpc_port,
            log_path=tmp_path / "drain-storage.log",
        )
        _wait_serving(process)
        # 启动完成后再冻结原生写入面：后续记录进入真实在途 I/O 挂起。
        stack.pause("tdengine")
        records = []
        for index in range(50):
            record = _wire_record(
                table=table,
                device=device,
                device_config_id=config_id,
                offset=index,
                values=(float(index), 1.0, 2.0),
                ts_text=f"2026-12-09T11:00:00.{index:06d}Z",
            )
            records.append(
                KafkaRecord(
                    topic=topic,
                    partition=0,
                    offset=index,
                    key=record.key,
                    value=record.value,
                )
            )
        await _produce(stack.kafka, topic, records)
        # 等首个挂起写真实进入未知态（持久阻断围栏出现）再停机，
        # 除高负载下"未及触写即停机"的时序抖动。
        fence_deadline = time.monotonic() + 60
        while time.monotonic() < fence_deadline:
            with closing(sqlite3.connect(old_root / "storage_metadata.sqlite3")) as probe:
                blocked = probe.execute("SELECT COUNT(*) FROM blocked_partitions").fetchone()[0]
            if blocked:
                break
            await asyncio.sleep(0.5)
        else:
            raise AssertionError("挂起写未在期限内形成围栏证据")
        # 停机：排空期限到达必须退出且不得宣布安全（rc=1 + 拒绝确认）。
        rc = process.stop(timeout=240)
        log_text = (tmp_path / "drain-storage.log").read_text(errors="replace")
        # 挂起 I/O 的结局必须是「不确认 + 持久围栏/失败退出」，绝非安全宣称。
        assert (
            "could not drain" in log_text
            or "failed closed" in log_text
            or "partition blocked" in log_text
        ), log_text[-500:]
        stack.unpause("tdengine")
    finally:
        with suppress(Exception):
            stack.unpause("tdengine")
        config_service.stop()
    committed = await _read_committed(stack.kafka, group, topic)
    assert committed is None or committed == 0, f"挂起 I/O 不得被确认: {committed}"
    assert rc in (0, 1), f"停机退出码异常: {rc}"
    # 持久阻断围栏保留未确认写入的责任证据。
    with closing(sqlite3.connect(old_root / "storage_metadata.sqlite3")) as check:
        blocked = check.execute("SELECT COUNT(*) FROM blocked_partitions").fetchone()[0]
    assert blocked == 1, f"未确认写必须留下持久围栏: {blocked}"


async def test_startup_sigterm_during_native_open_converges(
    stack: R5Stack, tmp_path: Path, namespace: Path
) -> None:
    """TDengine open() 悬挂期间 SIGTERM 必须收敛退出（§5 启动期排空）。"""
    suffix = uuid4().hex[:8]
    root = tmp_path / "sigterm-startup"
    root.mkdir(mode=0o700)
    table = _point_table(suffix)
    device = _device(table, suffix)
    archive = SemanticBindingArchive(root / "semantic-bindings")
    archive.pin(device, table)
    metadata = MetadataStore(root / "storage_metadata.sqlite3")
    metadata.open()
    try:
        metadata.register_semantic_binding(
            SemanticBinding(
                device=device,
                point_table=table,
                device_config_id=device_config_identity(device, table),
                point_table_id=point_table_identity(table),
            )
        )
        _pin_delivery(metadata, device, table)
    finally:
        metadata.close()
    grpc_port = _free_port()
    seed_copy = tmp_path / "configuration.sqlite3"
    _isolated_seed(seed_copy)
    source_host, source_port = stack.tdengine_rest.split(":")
    _configure_seed(
        seed_copy,
        data_root=root,
        kafka_servers=stack.kafka,
        kafka_topic=f"sigterm-{suffix}",
        kafka_group=f"grp-sigterm-{suffix}",
        tdengine_host=source_host,
        tdengine_port=int(source_port),
        grpc_port=grpc_port,
        farms=(_FARM,),
    )
    config_service = _ConfigService(seed_copy)
    try:
        stack.pause("tdengine")  # 原生 open() 真实悬挂
        process = _start_storage(
            config_port=config_service.port,
            grpc_port=grpc_port,
            log_path=tmp_path / "sigterm-startup.log",
        )
        await asyncio.sleep(3)
        started = time.monotonic()
        rc = process.stop(timeout=25)
        elapsed = time.monotonic() - started
        # 收敛可以由原生线程 read_timeout 收尾，但必须在有界时间内退出。
        assert elapsed < 20, f"启动期 SIGTERM 必须有界收敛: {elapsed}s"
        assert rc in (0, 1), rc
    finally:
        with suppress(Exception):
            stack.unpause("tdengine")
        config_service.stop()


# ---------------------------------------------------------------------------
# 正式容量工况：30 设备 × 500 点 × 10 Hz × 600 秒（任务 §7）
# ---------------------------------------------------------------------------


def _capacity_stats(port: int) -> dict[str, int]:
    from contracts import storage_service_pb2 as pb

    with closing(_storage_channel(port)) as channel:
        stub = storage_service_pb2_grpc.StorageServiceStub(channel)
        stats = stub.GetStorageStats(pb.GetStorageStatsRequest(), metadata=_metadata(), timeout=5)
    return {
        "persisted": stats.persisted_rows_total,
        "points": stats.persisted_points_total,
        "confirmed": stats.confirmed_records_total,
        "buffer": stats.buffer_rows,
        "unknown": stats.write_unknown_total,
        "conflicts": stats.schema_conflicts_total,
    }


def _verify_capacity_rows(
    process: _StorageProcess,
    endpoint: str,
    schema: WideSchema,
    device_ids: tuple[str, ...],
    start_us: int,
    cycles: int,
) -> None:
    """逐设备流式核对所有 SQL 列和质量位，另从分页 RPC 交叉验证首中尾三列。"""
    import taosws

    host, port = endpoint.split(":")
    connection = taosws.connect(
        user="root", password="taosdata", host=host, port=int(port), read_timeout="30s"
    )
    columns = ",".join(column.column_name for column in schema.columns)
    quality = b"\x55" * 125  # 500 个 GOOD，每点低位在前的 01。
    indices = (0, 249, 499)
    try:
        for index, device_id in enumerate(device_ids):
            table = f"{schema.database_name(_FARM)}.{schema.subtable_name(device_id)}"
            rows = connection.query(
                f"SELECT CAST(ts AS BIGINT),{columns},quality FROM {table} ORDER BY ts"
            )
            count = 0
            for cycle, row in enumerate(rows):
                assert int(row[0]) == start_us + cycle * 100_000
                base = index * 10_000_000 + cycle * 1000
                assert list(row[1:-1]) == [base + point + 0.5 for point in range(500)]
                assert bytes(row[-1]) == quality
                count += 1
            assert count == cycles, (device_id, count)
            state, samples = _query_samples(
                process,
                device_id=device_id,
                point_ids=tuple(f"p{point:03d}" for point in indices),
                point_table_id=schema.point_table_id,
                start_us=start_us,
                end_us=start_us + cycles * 100_000,
            )
            assert state == "ok", samples
            assert len(samples) == cycles
            for cycle, (ts, values) in enumerate(samples):
                assert ts == start_us + cycle * 100_000
                assert values == {
                    f"p{point:03d}": index * 10_000_000 + cycle * 1000 + point + 0.5
                    for point in indices
                }
    finally:
        connection.close()


async def test_formal_600s_capacity_30x500x10hz(
    stack: R5Stack, volume: dict[str, Any], chain_workspace: Path, namespace: Path
) -> None:
    """正式 600 秒工况：真实 serve 消费写入，每 30 秒采样吞吐/位点/积压/资源。"""
    tmp_path = chain_workspace
    suffix = uuid4().hex[:8]
    topic = f"capacity-{suffix}"
    group = f"grp-cap-{suffix}"
    farm = "simulation"
    device_count = 30
    point_count = 500
    duration_s = 600.0
    sample_interval_s = 30.0
    rate_hz = 10  # 每设备

    from contracts import configuration_pb2 as configuration_pb

    table = configuration_pb.RuntimePointTable(table_name=f"cap_pt_{suffix}", protocol="modbus")
    for index in range(point_count):
        table.points.add(
            point_name=f"p{index:03d}",
            protocol="modbus",
            raw_dtype="float64",
            dtype="float64",
        )
    table_id = point_table_identity(table)
    schema = WideSchema.build(
        point_table_id=table_id,
        data_level=WideDataLevel.PROTOCOL,
        points=tuple(PhysicalPoint(f"p{index:03d}", "DOUBLE") for index in range(point_count)),
        max_row_bytes=65536,
    )

    root = tmp_path / "capacity-instance"
    root.mkdir(mode=0o700)
    volume["provision"](root)
    identities: dict[str, str] = {}
    archive = SemanticBindingArchive(root / "semantic-bindings")
    metadata = MetadataStore(root / "storage_metadata.sqlite3")
    metadata.open()
    try:
        for index in range(device_count):
            device = configuration_pb.RuntimeDevice(
                device_id=f"wtg-cap-{index:03d}",
                farm_id=farm,
                protocol=table.protocol,
                point_table_name=table.table_name,
                device_type="wind_turbine",
            )
            archive.pin(device, table)
            identities[device.device_id] = device_config_identity(device, table)
            metadata.register_semantic_binding(
                SemanticBinding(
                    device=device,
                    point_table=table,
                    device_config_id=identities[device.device_id],
                    point_table_id=table_id,
                )
            )
            _pin_delivery(metadata, device, table, "capacity")
    finally:
        metadata.close()

    grpc_port = _free_port()
    seed_copy = tmp_path / "configuration.sqlite3"
    _isolated_seed(seed_copy)
    source_host, source_port = stack.tdengine_rest.split(":")
    _configure_seed(
        seed_copy,
        data_root=root,
        kafka_servers=stack.kafka,
        kafka_topic=topic,
        kafka_group=group,
        tdengine_host=source_host,
        tdengine_port=int(source_port),
        grpc_port=grpc_port,
        farms=(farm,),
    )
    config_service = _ConfigService(seed_copy)
    process = _start_storage(
        config_port=config_service.port,
        grpc_port=grpc_port,
        log_path=tmp_path / "capacity-storage.log",
    )
    samples: list[dict[str, Any]] = []
    cycles = int(duration_s * rate_hz)
    target_rate = device_count * rate_hz
    start_time = datetime.now(UTC).replace(microsecond=0) - timedelta(seconds=duration_s)
    load_task: asyncio.Task[None] | None = None
    try:
        _wait_serving(process)
        producer = AIOKafkaProducer(
            bootstrap_servers=stack.kafka, acks="all", max_batch_size=800_000
        )
        await producer.start()
        produced = 0
        ack_times: list[float] = []
        started = time.monotonic()

        async def produce_load() -> None:
            nonlocal produced
            for cycle in range(cycles):
                await asyncio.sleep(max(0.0, started + cycle / rate_hz - time.monotonic()))
                instant = start_time + timedelta(milliseconds=100 * cycle)
                at = (instant - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(microseconds=1)
                pending = []
                for index, (device_id, config_id) in enumerate(identities.items()):
                    payload = binary_record(
                        farm=farm,
                        device=device_id,
                        config=config_id,
                        level="protocol",
                        delivery="capacity-" + config_id,
                        collector="collector",
                        task="capacity",
                        at=at,
                        values=[
                            index * 10_000_000 + cycle * 1000 + point + 0.5
                            for point in range(point_count)
                        ],
                        qualities=["good"] * point_count,
                    )
                    pending.append(
                        await producer.send(
                            topic,
                            payload,
                            partition=0,
                            key=None,
                        )
                    )
                confirmed = await asyncio.gather(*pending)
                assert [item.offset for item in confirmed] == list(
                    range(produced, produced + device_count)
                )
                produced += device_count
                ack_times.append(time.monotonic() - started)

        try:
            load_task = asyncio.create_task(produce_load())
            for tick in range(1, int(duration_s / sample_interval_s) + 1):
                due = started + tick * sample_interval_s
                await asyncio.wait({load_task}, timeout=max(0.0, due - time.monotonic()))
                if load_task.done():
                    await load_task
                    await asyncio.sleep(max(0.0, due - time.monotonic()))
                sample = await asyncio.to_thread(_capacity_stats, grpc_port)
                committed = await _read_committed(stack.kafka, group, topic)
                samples.append(
                    {
                        **sample,
                        "t": time.monotonic() - started,
                        "produced": produced,
                        "committed": committed,
                        "backlog": produced - (committed or 0),
                    }
                )
                print("P3_SAMPLE=" + json.dumps(samples[-1], sort_keys=True))
            assert load_task.done(), f"600 秒内未完成全部发送，已确认 {produced} 行"
            await load_task
            assert ack_times[-1] <= duration_s
        finally:
            if load_task is not None and not load_task.done():
                load_task.cancel()
                await asyncio.gather(load_task, return_exceptions=True)
            await producer.stop()

        settle = started + duration_s + 180
        while True:
            final_committed = await _read_committed(stack.kafka, group, topic)
            final = _capacity_stats(grpc_port)
            if (
                final_committed == produced
                and final["confirmed"] == produced
                and not final["buffer"]
            ):
                break
            if time.monotonic() >= settle:
                break
            await asyncio.sleep(2)
        drain_seconds = time.monotonic() - started - duration_s
        first, last = samples[1], samples[-3]  # 60 s 到 540 s
        elapsed = last["t"] - first["t"]
        rates = {
            key: (last[key] - first[key]) / elapsed for key in ("persisted", "backlog", "buffer")
        }
        # 按固定窗口内实际获得 Kafka 确认的周期计数，避免 RPC 采样抖动改变分母。
        steady_cycles = sum(60.0 <= instant < 540.0 for instant in ack_times)
        rates["produced"] = steady_cycles * device_count / 480.0
        report = {
            "target": {
                "devices": device_count,
                "points": point_count,
                "hz": rate_hz,
                "seconds": duration_s,
            },
            "produced": produced,
            "final_committed": final_committed,
            "final": final,
            "samples": samples,
            "steady_rates": rates,
            "drain_seconds": drain_seconds,
            "three_outlets": "NOT_RUN (需 D12 部署栈)",
        }
        evidence = json.dumps(report, sort_keys=True)
        print("\nFORMAL_600S_CAPACITY=" + evidence)
        (tmp_path / "formal_600s_capacity.json").write_text(evidence, encoding="utf-8")
        # 先冻结截止时刻的确认数和斜率，再做物理核对。迟到的排空不能回填快照。
        _verify_capacity_rows(
            process,
            stack.tdengine_rest,
            schema,
            tuple(identities),
            int(start_time.timestamp()) * 1_000_000,
            cycles,
        )
        assert final_committed == produced == device_count * cycles
        assert final["persisted"] == final["confirmed"] == produced
        assert final["points"] == produced * point_count
        assert final["buffer"] == final["unknown"] == final["conflicts"] == 0
        assert rates["produced"] >= target_rate
        assert rates["persisted"] >= 0.95 * target_rate
        assert max(rates["backlog"], rates["buffer"]) <= 0.02 * target_rate
    finally:
        try:
            shutdown_rc = process.stop()
        finally:
            config_service.stop()
    assert shutdown_rc == 0
