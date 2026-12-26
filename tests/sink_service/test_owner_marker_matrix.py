"""Sink `.owner` 归属状态机 14 场景故障注入矩阵（任务书 §6.1）。

对真实 SinkRuntime 归属日志逐场景独立裁决：预约/激活/干净回执/回收/释放
的竞争窗口全部由真实实现执行；死亡所有者以真实短命进程的 (pid, start-tick)
身份伪造，PID 复用以存活 PID + 陈旧 start-tick 构造。

禁止以 TTL、PID 不存在即清、直接删除 .owner 或自动清理 UNKNOWN 通过本矩阵：
每个场景的期望行为严格来自冻结状态机。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from core.application.runtime_reload import RestartRequiredError
from sink_service.infrastructure.runtime import SinkRuntime
from sink_service.infrastructure.worker_process import _write_clean_exit_receipt
from tests.sink_service.modbus.modbus_dto import SINK_ID, field, modbus_sink_source

pytestmark = [pytest.mark.module, pytest.mark.reliability]


@pytest.fixture(autouse=True)
def _semantics_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "semantics"
    directory.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(directory))
    return directory


def _runtime(port: int = 5020) -> SinkRuntime:
    return SinkRuntime(modbus_sink_source(port=port))


def _fence_dir() -> Path:
    return Path(os.environ["WIND_HUB_SINK_SEMANTICS_DIR"]).parent / "fences"


def _dead_identity() -> tuple[int, str]:
    """Spawn a real process, capture its start tick, and let it exit."""
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
    )
    try:
        fields = Path(f"/proc/{child.pid}/stat").read_text(encoding="utf-8")
        start = fields.rsplit(")", 1)[1].strip().split()[19]
    finally:
        child.kill()
        child.wait(timeout=10)
    return child.pid, start


def _live_start(pid: int | None = None) -> str:
    target = os.getpid() if pid is None else pid
    fields = Path(f"/proc/{target}/stat").read_text(encoding="utf-8")
    return fields.rsplit(")", 1)[1].strip().split()[19]


def _host_identity() -> tuple[str, str]:
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    namespace = os.readlink("/proc/self/ns/pid")
    return boot_id, namespace


def _marker(
    path: Path,
    *,
    phase: str,
    token: str = "token-0",
    role: str = "realtime",
    service_id: str = SINK_ID,
    owner_pid: int,
    owner_start: str,
    worker_pid: int | None = None,
    worker_start: str | None = None,
    boot_id: str | None = None,
    namespace: str | None = None,
) -> None:
    boot, ns = _host_identity()
    record = {
        "version": 1,
        "phase": phase,
        "token": token,
        "role": role,
        "service_id": service_id,
        "config_hash": "a" * 64,
        "owner_pid": owner_pid,
        "owner_start": owner_start,
        "boot_id": boot_id or boot,
        "pid_namespace": namespace or ns,
    }
    if worker_pid is not None:
        record["worker_pid"] = worker_pid
        record["worker_start"] = worker_start or _live_start(worker_pid)
    path.write_text(
        json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8"
    )


def _paths(runtime: SinkRuntime, role: str = "realtime") -> tuple[Path, ...]:
    return runtime.journal.fence_paths(role, runtime.source)


# ---------------------------------------------------------------------------
# 1. Main 在预约前崩溃：无任何残留证据，新实例全角色干净。
# ---------------------------------------------------------------------------


def test_01_no_reservation_leaves_every_role_clean() -> None:
    runtime = _runtime()
    assert not runtime.journal.unsafe_roles
    assert not runtime.journal.startup_unresolved_roles


# ---------------------------------------------------------------------------
# 2. 创建部分 .owner 文件失败：只回滚本次自建路径，不触碰既有归属。
# ---------------------------------------------------------------------------


def test_02_partial_reservation_rolls_back_only_own_paths() -> None:
    runtime = SinkRuntime(modbus_sink_source(port=5020, delivery_count=2))
    source = runtime.source
    # 双物理端点 → 两条归属路径。
    second = source.config.sink.targets.add()
    second.CopyFrom(source.config.sink.targets[0])
    second.id = "modbus-view-2"
    second.port = 5021
    source.config.sink.deliveries[1].sink_id = second.id
    paths = _paths(runtime)
    assert len(paths) == 2
    # 第二条路径上存在他人（存活）归属：O_EXCL 撞车。
    _marker(
        paths[1],
        phase="active",
        token="foreign",
        service_id="another-service",
        owner_pid=os.getpid(),
        owner_start=_live_start(),
    )
    with pytest.raises(OSError):
        runtime.journal.claim_fence("realtime", source)
    # 自建的第一条已回滚；外来归属原样保留。
    assert not paths[0].exists()
    assert paths[1].exists()
    assert "realtime" not in runtime.journal.unsafe_roles


# ---------------------------------------------------------------------------
# 3/4. 预约后、激活（PID 持久化）前崩溃：reserved 证据 + 所有者死亡 → 可安全回收。
# ---------------------------------------------------------------------------


def test_03_reserved_owner_death_is_recoverable() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    owner_pid, owner_start = _dead_identity()
    _marker(path, phase="reserved", owner_pid=owner_pid, owner_start=owner_start)
    recovered = runtime.journal.recover_safe_fences("realtime", _paths(runtime))
    assert recovered
    assert not path.exists()


def test_04_spawned_but_unpersisted_reservation_is_recoverable() -> None:
    # spawn 后、PID 持久化前崩溃：证据仍是 reserved（闸门未开、零 I/O）；
    # 孤儿子进程在闸门 30s 超时后无 I/O 退出，回收安全。
    runtime = _runtime()
    path = _paths(runtime)[0]
    owner_pid, owner_start = _dead_identity()
    _marker(path, phase="reserved", owner_pid=owner_pid, owner_start=owner_start)
    fresh = _runtime()
    assert not fresh.journal.unsafe_roles
    assert not path.exists()


# ---------------------------------------------------------------------------
# 5. PID 持久化后、激活前崩溃：active 证据无法自证"闸门未开"，保持拒绝抢占。
# ---------------------------------------------------------------------------


def test_05_unactivated_active_marker_is_never_auto_reclaimed() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    owner_pid, owner_start = _dead_identity()
    worker_pid, worker_start = _dead_identity()
    _marker(
        path,
        phase="active",
        owner_pid=owner_pid,
        owner_start=owner_start,
        worker_pid=worker_pid,
        worker_start=worker_start,
    )
    recovered = runtime.journal.recover_safe_fences("realtime", _paths(runtime))
    assert not recovered
    assert path.exists()
    fresh = _runtime()
    assert "realtime" in fresh.journal.unsafe_roles
    assert "realtime" in fresh.journal.startup_unresolved_roles


# ---------------------------------------------------------------------------
# 6. 激活并执行过 I/O 后异常退出：无干净回执 = UNKNOWN，保持拒绝抢占。
# ---------------------------------------------------------------------------


def test_06_abnormal_exit_stays_unknown() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    owner_pid, owner_start = _dead_identity()
    worker_pid, worker_start = _dead_identity()
    _marker(
        path,
        phase="active",
        owner_pid=owner_pid,
        owner_start=owner_start,
        worker_pid=worker_pid,
        worker_start=worker_start,
    )
    fresh = _runtime()
    assert "realtime" in fresh.journal.unsafe_roles
    assert path.exists()


# ---------------------------------------------------------------------------
# 7/8/9. 干净回执 + 双进程退出 → RECOVERABLE 并安全释放。
# ---------------------------------------------------------------------------


def test_07_clean_receipt_survives_main_crash_and_is_recoverable() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    owner_pid, owner_start = _dead_identity()
    worker_pid, worker_start = _dead_identity()
    _marker(
        path,
        phase="clean",
        owner_pid=owner_pid,
        owner_start=owner_start,
        worker_pid=worker_pid,
        worker_start=worker_start,
    )
    fresh = _runtime()
    assert not fresh.journal.unsafe_roles
    assert not path.exists()


def test_08_clean_receipt_roundtrip_on_live_worker() -> None:
    """真实回执写入：激活后的 worker 干净退出必须把 active 转为 clean。"""
    runtime = _runtime()
    runtime.journal.claim_fence("realtime", runtime.source)
    runtime.journal.activate_fence("realtime", os.getpid())
    path = _paths(runtime)[0]
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["phase"] == "active"
    _write_clean_exit_receipt((str(path),))
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["phase"] == "clean"
    assert record["worker_pid"] == os.getpid()


def test_09_clean_receipt_requires_matching_worker_identity() -> None:
    """回执不得被非持有 worker 冒领：身份不匹配即拒绝改写。"""
    runtime = _runtime()
    runtime.journal.claim_fence("realtime", runtime.source)
    runtime.journal.activate_fence("realtime", os.getpid())
    path = _paths(runtime)[0]
    record = json.loads(path.read_text(encoding="utf-8"))
    record["worker_pid"] = record["worker_pid"] + 1
    path.write_text(json.dumps(record, sort_keys=True) + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="clean worker"):
        _write_clean_exit_receipt((str(path),))
    assert json.loads(path.read_text(encoding="utf-8"))["phase"] == "active"


# ---------------------------------------------------------------------------
# 10. PID 复用 / boot epoch / PID namespace 变化。
# ---------------------------------------------------------------------------


def test_10_reused_pid_with_stale_start_tick_is_recoverable() -> None:
    runtime = _runtime()
    path = _paths(runtime)[0]
    _dead_pid, dead_start = _dead_identity()
    # 存活 PID + 陈旧 start-tick = PID 被复用的死亡所有者。
    _marker(path, phase="reserved", owner_pid=os.getpid(), owner_start=dead_start)
    recovered = runtime.journal.recover_safe_fences("realtime", _paths(runtime))
    assert recovered
    assert not path.exists()


def test_10b_foreign_boot_or_namespace_evidence_is_never_reclaimed() -> None:
    runtime = _runtime()
    owner_pid, owner_start = _dead_identity()
    for tag, boot, ns in (
        ("boot", "00000000-0000-0000-0000-000000000000", None),
        ("namespace", None, "/proc/1/ns/pid"),
    ):
        path = _paths(runtime)[0]
        _marker(
            path,
            phase="reserved",
            owner_pid=owner_pid,
            owner_start=owner_start,
            boot_id=boot,
            namespace=ns,
        )
        assert not runtime.journal.recover_safe_fences("realtime", _paths(runtime)), tag
        assert path.exists(), tag
        path.unlink()


# ---------------------------------------------------------------------------
# 11. 两个 Main 并发预约同一物理端点：恰一个成功，且互斥由文件锁串行。
# ---------------------------------------------------------------------------


def test_11_concurrent_reservation_is_exclusive() -> None:
    source = modbus_sink_source(port=5020)
    first, second = _runtime(), _runtime()
    results: list[str] = []
    barrier = threading.Barrier(2)

    def attempt(name: str, runtime: SinkRuntime) -> None:
        barrier.wait()
        try:
            runtime.journal.claim_fence("realtime", source)
            results.append(f"{name}:ok")
        except BaseException as exc:  # noqa: BLE001 - 记录竞争结局
            results.append(f"{name}:{type(exc).__name__}")

    threads = [
        threading.Thread(target=attempt, args=("a", first)),
        threading.Thread(target=attempt, args=("b", second)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert sorted(result.split(":", 1)[1] for result in results) == [
        "FileExistsError",
        "ok",
    ]


# ---------------------------------------------------------------------------
# 12. 旧格式、损坏、符号链接与权限问题：一律不静默清理。
# ---------------------------------------------------------------------------


def test_12_legacy_corrupt_and_symlink_evidence_is_never_cleared() -> None:
    owner_pid, owner_start = _dead_identity()

    # (a) 旧格式哈希命名 .owner：检出即禁止回收。
    runtime = _runtime()
    import hashlib

    legacy = _fence_dir() / f"{hashlib.sha256(f'{SINK_ID}:realtime'.encode()).hexdigest()}.owner"
    _fence_dir().mkdir(parents=True, exist_ok=True)
    legacy.write_text("realtime:" + "a" * 64 + "\n", encoding="utf-8")
    fresh = _runtime()
    assert "realtime" in fresh.journal.unsafe_roles
    assert legacy.exists()
    legacy.unlink()

    # (b) JSON 损坏。
    runtime = _runtime()
    path = _paths(runtime)[0]
    path.write_text("{not json", encoding="utf-8")
    assert not runtime.journal.recover_safe_fences("realtime", _paths(runtime))
    assert path.exists()
    path.unlink()

    # (c) 归属文件是符号链接（O_NOFOLLOW 拒绝）。
    target = _fence_dir() / "elsewhere.json"
    _marker(target, phase="reserved", owner_pid=owner_pid, owner_start=owner_start)
    path.symlink_to(target)
    assert not runtime.journal.recover_safe_fences("realtime", _paths(runtime))
    path.unlink()
    target.unlink()


# ---------------------------------------------------------------------------
# 13. Reload 前后物理目标变化：历史目标归属仍被同 Service 回收观察。
# ---------------------------------------------------------------------------


def test_13_historical_target_markers_are_observed_after_reload() -> None:
    old = _runtime(port=5020)
    old_paths = _paths(old)
    owner_pid, owner_start = _dead_identity()
    _marker(old_paths[0], phase="reserved", owner_pid=owner_pid, owner_start=owner_start)
    # Reload 后物理目标改为 5021：旧目标证据仍纳入同 Service/角色回收。
    fresh = _runtime(port=5021)
    assert not fresh.journal.unsafe_roles
    assert not old_paths[0].exists()


# ---------------------------------------------------------------------------
# 14. 单角色故障不影响另一角色与管理面。
# ---------------------------------------------------------------------------


def test_14_one_unsafe_role_does_not_block_the_other_role() -> None:
    source = modbus_sink_source(port=5020, delivery_count=2)
    # 第二条 Delivery 改为 reliable 并绑定 Kafka 目标（sink_plan 模式校验）。
    kafka = source.config.sink.targets.add()
    kafka.id = "kafka-main"
    kafka.target_type = "kafka"
    kafka.hostname = "127.0.0.1"
    kafka.port = 9092
    kafka.enabled = True
    for column, value in (
        ("bootstrap_servers", '["127.0.0.1:9092"]'),
        ("topic", "windhub-history"),
        ("acks", "all"),
        ("write_timeout_ms", 1000),
    ):
        kafka.target_parameters.append(field(column, value))
    source.config.sink.deliveries[1].delivery_mode = "reliable"
    source.config.sink.deliveries[1].sink_id = "kafka-main"
    parameters = source.config.sink.deliveries[1].delivery_parameters
    for item in list(parameters):
        if item.column not in {"sampling_multiplier", "source_interval_ms"}:
            parameters.remove(item)
    runtime = SinkRuntime(source)
    runtime._mark_unsafe("realtime")
    # reliable 角色仍可正常预约真实端点归属。
    runtime.journal.claim_fence("reliable", runtime.source)
    assert runtime.journal.fence_owned["reliable"]
    assert "reliable" not in runtime.journal.unsafe_roles
    # 管理面事件记录保持可用。
    runtime.record("WORKER_EXITED", "realtime", "ERROR")
    assert any(event.code == "WORKER_EXITED" for event in runtime._events)


# ---------------------------------------------------------------------------
# 15/16. 本轮加固校验：证据被替换时不得清理（未激活丢弃）或回滚误删。
# ---------------------------------------------------------------------------


def test_15_unactivated_discard_refuses_tampered_evidence() -> None:
    """未激活围栏清理必须校验 token 与完整身份（cb3e2fa84）。"""
    runtime = _runtime()
    runtime.journal.claim_fence("realtime", runtime.source)
    path = _paths(runtime)[0]
    # 归属冲突：标记被其他所有者替换（token 不匹配）。
    _marker(
        path,
        phase="reserved",
        token="foreign-takeover",
        owner_pid=os.getpid(),
        owner_start=_live_start(),
    )
    with pytest.raises(RestartRequiredError):
        runtime.journal.discard_unactivated_fence("realtime")
    assert path.exists(), "身份不符的证据绝不能被清理"
    assert json.loads(path.read_text(encoding="utf-8"))["token"] == "foreign-takeover"
    assert "realtime" in runtime.journal.unsafe_roles


def test_16_partial_rollback_never_deletes_replaced_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """部分预约回滚只删本事务自己的记录：被替换的归属证据必须原样保留。"""
    runtime = SinkRuntime(modbus_sink_source(port=5020, delivery_count=2))
    source = runtime.source
    second = source.config.sink.targets.add()
    second.CopyFrom(source.config.sink.targets[0])
    second.id = "modbus-view-2"
    second.port = 5021
    source.config.sink.deliveries[1].sink_id = second.id
    paths = _paths(runtime)
    assert len(paths) == 2
    real_open = os.open
    claims = {"count": 0}

    def racing_open(name, flags, *args, **kwargs):  # noqa: ANN001
        if flags & os.O_CREAT and str(name).endswith(".owner"):
            claims["count"] += 1
            if claims["count"] == 2:
                # 竞争窗口：第一条预约标记在建第二条期间被他人替换。
                _marker(
                    paths[0],
                    phase="active",
                    token="foreign-takeover",
                    owner_pid=os.getpid(),
                    owner_start=_live_start(),
                )
                raise FileExistsError(17, "File exists", str(name))
        return real_open(name, flags, *args, **kwargs)

    monkeypatch.setattr("sink_service.infrastructure.ownership.os.open", racing_open)
    with pytest.raises(OSError):
        runtime.journal.claim_fence("realtime", source)
    monkeypatch.undo()
    record = json.loads(paths[0].read_text(encoding="utf-8"))
    assert record["token"] == "foreign-takeover", "回滚绝不能误删替换后的他人证据"
    assert "realtime" in runtime.journal.unsafe_roles
