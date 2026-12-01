"""Integration：Server 出站 gRPC 适配器 ↔ 真实 Collector 进程（v1 双服务）。

起真实 Collector subprocess，用 Server 生产路径的 ``CollectorGrpcClient``
完成 round trip：身份/状态/清单查询 → 只读快照（GetConfigSnapshot）→
设备级 START/STOP（管理员令牌 + task.revision 栅栏）。

配置写路径已退役（D6-R3 §10 退役验证）：Configuration Repository 是唯一
配置发布方，PushConfigSnapshot/ApplyConfigSnapshot 无条件 fail-closed
（FAILED_PRECONDITION），任何文档（合法或含未知字段）都不得经旁路触达
运行时；文档级校验语义由 Configuration Repository 承担。未携带管理员
令牌的 START 必须 fail-closed（PERMISSION_DENIED），陈旧 revision 必须映射
为 ``CollectorTaskConflictError``（裸链路上为 ABORTED）。
"""

from __future__ import annotations

from pathlib import Path

import grpc
import pytest
import yaml

from collector.application.config_models import snapshot_digest
from contracts import collector_pb2_grpc, common_pb2, common_pb2_grpc
from tests.support import control
from tests.support.collector_config_tree import (
    DEVICE_INSTANCE_ID,
    INSTANCE_VERSION,
    SERVICE_NAME,
    SYSTEM_ADMIN_TOKEN,
    TASK_INSTANCE_ID,
    write_collector_modbus_tree,
)
from tests.support.process import CollectorProcess
from tests.support.wait import wait_until
from web_server.adapter.outbound.grpc.collector import CollectorGrpcClient

pytestmark = [pytest.mark.modbus, pytest.mark.real_service]

DEVICE_ID = "modbus-1"
# write_collector_modbus_tree 的组任务身份（任务键即任务身份，非设备身份）。
TASK_ID = "turbine_all"
SITE_ID = "test"
WORKER_ID = "it-rpc"
ADMIN_METADATA = (("x-windhub-admin-token", SYSTEM_ADMIN_TOKEN),)


@pytest.fixture
async def stack(
    modbus_server,
    collector_factory,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[CollectorGrpcClient, Path, CollectorProcess]:
    tree = write_collector_modbus_tree(tmp_path / "v2cfg", modbus_server.port)
    proc: CollectorProcess = await collector_factory(tree, collector_id=WORKER_ID)
    monkeypatch.setenv("WIND_HUB_COLLECTOR_ADMIN_TOKEN", SYSTEM_ADMIN_TOKEN)
    client = CollectorGrpcClient(proc.grpc_target)
    try:
        yield client, tree, proc
    finally:
        await client.close()


def _devices_relative() -> str:
    return f"instances/device_{DEVICE_INSTANCE_ID}_v{INSTANCE_VERSION}.yaml"


def _devices_doc(tree: Path) -> dict:
    return yaml.safe_load((tree / _devices_relative()).read_text(encoding="utf-8"))


def _collect_files(tree: Path) -> dict[str, bytes]:
    """镜像生产 SnapshotRepository.collect_source 的 Collector -owned 文件集。

    选中集合为四个 Deployment 选中文档 + 两个唯一 catalog + 三个模板目录
    （非递归 glob）；树内其他服务文档/实例、observability 与 sinks 模板、
    tasks 目录都不属于 Collector 快照，多算或 rglob 全量都会与代际
    revision 不一致。
    """
    files: dict[str, bytes] = {}
    for relative in (
        f"services/{SERVICE_NAME}",
        f"instances/site_{SITE_ID}_v{INSTANCE_VERSION}.yaml",
        _devices_relative(),
        f"instances/collector_tasks_{TASK_INSTANCE_ID}_v{INSTANCE_VERSION}.yaml",
    ):
        files[relative] = (tree / relative).read_bytes()
    for prefix in ("units_standard", "business_points_standard"):
        matches = sorted((tree / "templates").glob(f"{prefix}_v*.yaml"))
        assert len(matches) == 1, matches
        files[f"templates/{matches[0].name}"] = matches[0].read_bytes()
    for category in ("protocols", "device_models", "point_tables"):
        folder = tree / "templates" / category
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.yaml")):
            files[path.relative_to(tree).as_posix()] = path.read_bytes()
    return files


def _tree_digest(tree: Path) -> str:
    """按 v1 整盘快照口径（collect_source 文件集）计算期望 revision。"""
    return snapshot_digest(_collect_files(tree))


class TestQueryRoundTrip:
    async def test_config_status_reports_identity_and_revision(self, stack) -> None:
        grpc_client, _tree, proc = stack
        status = await grpc_client.config_status()

        assert status.collector_id == WORKER_ID
        assert status.runtime_running is True
        assert status.active_revision

        # v1 身份语义：process_role 固定 collector，service_id 即实例身份。
        info = await control.collector_info(proc.grpc_target)
        assert info.process_role == "collector"
        assert info.service_id == WORKER_ID
        assert await control.config_revision(proc.grpc_target) == status.active_revision

    async def test_runtime_status_and_metrics(self, stack) -> None:
        grpc_client, _, _ = stack
        runtime = await grpc_client.runtime_status()
        assert runtime.running is True
        assert runtime.device_count == 1

        metrics = await grpc_client.metrics_snapshot()
        assert metrics.counters is not None

    async def test_inventory_queries(self, stack) -> None:
        grpc_client, _, _ = stack
        devices = await grpc_client.list_devices()
        assert [d.device_id for d in devices] == [DEVICE_ID]

        tasks = await grpc_client.list_tasks()
        # 任务键为 collector_tasks Instance 的任务名（turbine_all 组任务），
        # device 为该任务覆盖的设备；task_id 不等于 device_id。
        assert [(t.task_id, t.device) for t in tasks] == [(TASK_ID, DEVICE_ID)]
        assert tasks[0].runtime_state == "stopped"

        instances = await grpc_client.list_task_instances()
        assert [i.instance_id for i in instances] == [DEVICE_ID]


class TestConfigRoundTrip:
    async def test_get_config_revision_matches_on_disk_hash(self, stack) -> None:
        _, tree, proc = stack
        revision = await control.config_revision(proc.grpc_target)
        # v1 revision 是整盘有效文件集的字节级摘要，不再是单文档 config_hash。
        assert revision == _tree_digest(tree)

    async def test_legacy_validate_write_path_is_retired_failing_closed(self, stack) -> None:
        """快照事务写路径已退役：合法文档与含未知字段文档都不得经 Push 触达运行时。

        文档级“接受当前 / 拒绝未知字段”语义由 Configuration Repository 的
        validate_only 承担（tests/configuration_service）；Collector 侧只读
        快照仍在（test_config_requires_admin_token），写路径无旁路。
        """
        _, _tree, proc = stack
        revision = await control.config_revision(proc.grpc_target)
        doc = _devices_doc(_tree)
        bad = dict(doc)
        bad["devices"] = {k: dict(v) for k, v in doc["devices"].items()}
        bad["devices"][DEVICE_ID]["bogus_field"] = 1

        for payload in (yaml.safe_dump(doc), yaml.safe_dump(bad)):
            data = payload.encode("utf-8")
            channel = grpc.aio.insecure_channel(proc.grpc_target)
            try:
                with pytest.raises(grpc.aio.AioRpcError) as error:
                    await common_pb2_grpc.CommonServiceStub(channel).PushConfigSnapshot(
                        common_pb2.PushConfigSnapshotRequest(
                            files=[
                                common_pb2.SnapshotFile(
                                    relative_path=_devices_relative(),
                                    content=data,
                                    size_bytes=len(data),
                                )
                            ],
                            expected_revision=revision,
                        ),
                        metadata=ADMIN_METADATA,
                        timeout=10,
                    )
                assert error.value.code() == grpc.StatusCode.FAILED_PRECONDITION
            finally:
                await channel.close()

    async def test_legacy_replace_write_path_is_retired_and_never_moves_revision(
        self, stack
    ) -> None:
        """陈旧 revision 与替换落盘都随写路径退役：任何 Push/Apply 均不改 revision。"""
        _, tree, proc = stack
        revision = await control.config_revision(proc.grpc_target)
        doc = _devices_doc(tree)
        candidate = dict(doc)
        candidate["devices"] = {k: dict(v) for k, v in doc["devices"].items()}
        candidate["devices"][DEVICE_ID]["endpoint"] = dict(
            candidate["devices"][DEVICE_ID]["endpoint"], port=1503
        )
        candidate_content = yaml.safe_dump(candidate).encode("utf-8")

        files = await control.disk_snapshot_files(proc.grpc_target)
        push_requests = (
            ("0" * 64, sorted(files.items())),
            (revision, [(_devices_relative(), candidate_content)]),
        )
        for expected_revision, entries in push_requests:
            channel = grpc.aio.insecure_channel(proc.grpc_target)
            try:
                with pytest.raises(grpc.aio.AioRpcError) as error:
                    await common_pb2_grpc.CommonServiceStub(channel).PushConfigSnapshot(
                        common_pb2.PushConfigSnapshotRequest(
                            files=[
                                common_pb2.SnapshotFile(
                                    relative_path=path,
                                    content=data,
                                    size_bytes=len(data),
                                )
                                for path, data in entries
                            ],
                            expected_revision=expected_revision,
                        ),
                        metadata=ADMIN_METADATA,
                        timeout=10,
                    )
                assert error.value.code() == grpc.StatusCode.FAILED_PRECONDITION
                with pytest.raises(grpc.aio.AioRpcError) as apply_error:
                    await common_pb2_grpc.CommonServiceStub(channel).ApplyConfigSnapshot(
                        common_pb2.ApplyConfigSnapshotRequest(
                            candidate_id="retired-candidate",
                            expected_revision=expected_revision,
                        ),
                        metadata=ADMIN_METADATA,
                        timeout=10,
                    )
                assert apply_error.value.code() == grpc.StatusCode.FAILED_PRECONDITION
            finally:
                await channel.close()
        # 被拒绝的写入不移动磁盘 revision，也不改变已提交快照内容。
        assert await control.config_revision(proc.grpc_target) == revision
        assert await control.disk_snapshot_files(proc.grpc_target) == files

    async def test_config_requires_admin_token(self, stack) -> None:
        _, _, proc = stack
        channel = grpc.aio.insecure_channel(proc.grpc_target)
        try:
            with pytest.raises(grpc.aio.AioRpcError) as error:
                await common_pb2_grpc.CommonServiceStub(channel).GetConfigSnapshot(
                    common_pb2.GetConfigSnapshotRequest(scope=common_pb2.SNAPSHOT_SCOPE_DISK),
                    timeout=5,
                )
            assert error.value.code() == grpc.StatusCode.PERMISSION_DENIED
        finally:
            await channel.close()


class TestDeviceStartStopFencing:
    async def test_start_without_admin_token_is_denied(self, stack) -> None:
        _, _, proc = stack
        revision = await control.config_revision(proc.grpc_target)
        channel = grpc.aio.insecure_channel(proc.grpc_target)
        try:
            with pytest.raises(grpc.aio.AioRpcError) as error:
                await collector_pb2_grpc.CollectorServiceStub(channel).StartTask(
                    common_pb2.OperationRequest(
                        id=TASK_ID,
                        expected_revision=revision,
                    ),
                    timeout=5,
                )
            assert error.value.code() == grpc.StatusCode.PERMISSION_DENIED
        finally:
            await channel.close()

    async def test_start_stop_cycle_converges_and_persists(self, stack) -> None:
        grpc_client, _tree, proc = stack
        committed_before = await control.disk_snapshot_files(proc.grpc_target)

        # START 被接受即返回；actual_state 向 RUNNING 的收敛由采集侧异步完成，
        # 与 uc07 系统测试的 start_task + wait_actual 模式一致。
        started = await grpc_client.start_task(TASK_ID)
        assert started.device == DEVICE_ID
        assert started.enabled is True

        async def _running() -> bool | None:
            states = await control.instance_states(proc.grpc_target)
            return states == {f"{TASK_ID}:{DEVICE_ID}": "RUNNING"} or None

        await wait_until(_running, timeout=10, description="device RUNNING after START")

        # START 意图持久化在版本绑定 task_intents 存储（不改写已发布配置），
        # 进程边界可观察口径是 GetTask 的 desired_state 与不变的已提交快照；
        # 跨进程冷恢复由 tests/system/runtime/test_desired_state_restore.py 钉死。
        assert (await control.get_task(proc.grpc_target, TASK_ID)).desired_state == "START"
        assert await control.disk_snapshot_files(proc.grpc_target) == committed_before

        stopped = await grpc_client.stop_task(TASK_ID)
        assert stopped.enabled is False

        async def _stopped() -> bool | None:
            states = await control.instance_states(proc.grpc_target)
            return states == {f"{TASK_ID}:{DEVICE_ID}": "STOPPED"} or None

        await wait_until(_stopped, timeout=10, description="device STOPPED after STOP")
        assert (await control.get_task(proc.grpc_target, TASK_ID)).desired_state == "STOP"
        assert await control.disk_snapshot_files(proc.grpc_target) == committed_before

    async def test_stale_revision_start_is_aborted(self, stack) -> None:
        """真实链路上陈旧 revision 必须被拒绝（ABORTED）。

        ABORTED → CollectorTaskConflictError 的出站映射由
        tests/web_server/test_grpc_wire_conversion.py 在端口单测钉死。
        """
        _, _, proc = stack
        channel = grpc.aio.insecure_channel(proc.grpc_target)
        try:
            with pytest.raises(grpc.aio.AioRpcError) as error:
                await collector_pb2_grpc.CollectorServiceStub(channel).StartTask(
                    common_pb2.OperationRequest(
                        id=TASK_ID,
                        expected_revision="0" * 64,
                    ),
                    metadata=ADMIN_METADATA,
                    timeout=5,
                )
            assert error.value.code() == grpc.StatusCode.ABORTED
        finally:
            await channel.close()

    async def test_unknown_device_is_not_found(self, stack) -> None:
        grpc_client, _, proc = stack
        with pytest.raises(grpc.aio.AioRpcError) as error:
            await grpc_client.start_task("ghost-device")
        assert error.value.code() == grpc.StatusCode.NOT_FOUND
        with pytest.raises(grpc.aio.AioRpcError) as error:
            await control.get_task(proc.grpc_target, "ghost-device")
        assert error.value.code() == grpc.StatusCode.NOT_FOUND
