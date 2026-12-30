"""SafetyStore 组件测试：真实 SQLite（WAL/FULL），不模拟数据库。"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from commander.application.control import CommandControl
from commander.application.persistence import BufferedJournal
from commander.domain.command import (
    CommandOutcome,
    CommandResult,
    CommandSpec,
    CommandState,
    CommandStateError,
)
from commander.infrastructure.persistence.safety_store import (
    RepositoryError,
    SafetyStore,
)
from core.domain.sample_value import WritableScalar

from ..seed_safety import seed_accept, seed_transition

pytestmark = pytest.mark.module


def _spec(
    device: str = "WT01", point: str = "setpoint", value: WritableScalar = 12.5
) -> CommandSpec:
    return CommandSpec(device, point, value, "ref-abc")


def _must(result: CommandResult | None) -> CommandResult:
    assert result is not None
    return result


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[SafetyStore]:
    repository = SafetyStore(tmp_path / "commander.db")
    yield repository
    repository.close()


def test_accept_persists_batch_with_shared_request_and_ordered_seq(repo: SafetyStore) -> None:
    accepted = seed_accept(
        repo,
        [_spec(point="a"), _spec(point="b")],
        caller_id="operator-1",
    )
    assert len(accepted) == 2
    assert accepted[0].request_id == accepted[1].request_id
    assert accepted[0].command_id != accepted[1].command_id
    assert accepted[0].receive_seq == 1
    assert accepted[1].receive_seq == 2
    results = repo.get_request(accepted[0].request_id, "operator-1")
    assert [result.command.spec.point_id for result in results] == ["a", "b"]
    got = _must(repo.get(accepted[0].command_id))
    assert got is not None
    assert got.state is CommandState.ACCEPTED
    assert got.command.caller_id == "operator-1"
    assert got.completed_at is None


def test_rejects_empty_batch_and_blank_caller(repo: SafetyStore) -> None:
    with pytest.raises(ValueError):
        seed_accept(repo, [], caller_id="x")
    with pytest.raises(ValueError):
        seed_accept(repo, [_spec()], caller_id=" ")


def test_full_lifecycle_events_and_terminal_once(repo: SafetyStore) -> None:
    command = seed_accept(repo, [_spec()], caller_id="op")[0]
    seed_transition(repo, command.command_id, CommandState.CONNECTING)
    seed_transition(repo, command.command_id, CommandState.EXECUTING)
    seed_transition(
        repo,
        command.command_id,
        CommandState.SUCCEEDED,
        outcome=CommandOutcome.CONFIRMED_SUCCESS,
    )
    result = _must(repo.get(command.command_id))
    assert result is not None
    assert result.state is CommandState.SUCCEEDED
    assert result.outcome is CommandOutcome.CONFIRMED_SUCCESS
    assert result.completed_at is not None
    with pytest.raises(CommandStateError):
        seed_transition(
            repo,
            command.command_id,
            CommandState.FAILED,
            outcome=CommandOutcome.CONFIRMED_FAILURE,
        )


def test_illegal_transition_rolls_back_and_keeps_repository_usable(repo: SafetyStore) -> None:
    command = seed_accept(repo, [_spec()], caller_id="op")[0]
    with pytest.raises(CommandStateError):
        seed_transition(
            repo,
            command.command_id,
            CommandState.SUCCEEDED,  # ACCEPTED -> SUCCEEDED 非法
            outcome=CommandOutcome.CONFIRMED_SUCCESS,
        )
    # 领域校验发生在 INSERT 之前；非法转移后仓储继续可用。
    assert repo.operational
    seed_transition(repo, command.command_id, CommandState.CONNECTING)
    assert _must(repo.get(command.command_id)).state is CommandState.ACCEPTED


def test_recover_all_unfinished_commands_are_conservatively_unknown(
    repo: SafetyStore,
) -> None:
    """v1_22 §9.5：所有无 COMPLETED 的受理一律 UNKNOWN/UNKNOWN，绝不判 NOT_SENT。

    缓冲 T2 可能在崩溃前已触发物理 I/O，缺持久 T2 不证明未发送；
    已见 EXECUTING、仅 ACCEPTED、仅 CONNECTING 三种未完结形态同规则保守裁决。
    """
    # T2 已落盘：崩溃恢复必须 UNKNOWN，绝不假定未发送。
    t2 = seed_accept(repo, [_spec()], caller_id="op")[0]
    seed_transition(repo, t2.command_id, CommandState.CONNECTING)
    seed_transition(repo, t2.command_id, CommandState.EXECUTING)
    # 更早阶段崩溃：仅 ACCEPTED 与仅 CONNECTING，同样不得判 NOT_SENT。
    accepted_only = seed_accept(repo, [_spec(point="b")], caller_id="op")[0]
    connecting = seed_accept(repo, [_spec(point="c")], caller_id="op")[0]
    seed_transition(repo, connecting.command_id, CommandState.CONNECTING)
    finished = seed_accept(repo, [_spec(point="d")], caller_id="op")[0]
    seed_transition(repo, finished.command_id, CommandState.CONNECTING)
    seed_transition(repo, finished.command_id, CommandState.EXECUTING)
    seed_transition(
        repo,
        finished.command_id,
        CommandState.SUCCEEDED,
        outcome=CommandOutcome.CONFIRMED_SUCCESS,
    )

    recovered = repo.recover()
    assert set(recovered) == {
        t2.command_id,
        accepted_only.command_id,
        connecting.command_id,
    }

    for unfinished in (t2, accepted_only, connecting):
        result = _must(repo.get(unfinished.command_id))
        assert result.state is CommandState.UNKNOWN
        assert result.outcome is CommandOutcome.UNKNOWN
    # 恢复幂等：第二次没有待决命令。
    assert repo.recover() == ()
    done = _must(repo.get(finished.command_id))
    assert done.state is CommandState.SUCCEEDED


def test_recovery_survives_process_restart_with_real_reopen(tmp_path: Path) -> None:
    db = tmp_path / "commander.db"
    first = SafetyStore(db)
    command = seed_accept(first, [_spec()], caller_id="op")[0]
    seed_transition(first, command.command_id, CommandState.CONNECTING)
    seed_transition(first, command.command_id, CommandState.EXECUTING)
    first.close()

    second = SafetyStore(db)
    try:
        recovered = second.recover()
        assert recovered == (command.command_id,)
        result = _must(second.get(command.command_id))
        assert result.state is CommandState.UNKNOWN
        assert result.outcome is CommandOutcome.UNKNOWN
    finally:
        second.close()


def test_each_submission_creates_fresh_request_per_rr02(repo: SafetyStore) -> None:
    """RR-02（v1_68 裁定语义）：显式提交新 request_id 即独立控制请求，重新准入、审计并执行。

    服务端幂等身份是 (caller_id, request_id, 规范化内容指纹)；同身份重试的幂等
    返回与异内容冲突见 test_queued_executor 同身份用例，仓储层以指纹冲突拒绝兜底。
    """
    specs = [_spec()]
    first = seed_accept(repo, specs, caller_id="op")
    second = seed_accept(repo, specs, caller_id="op")
    # 新 request_id、新 command_id、receive_seq 全局递增。
    assert first[0].request_id != second[0].request_id
    assert first[0].command_id != second[0].command_id
    assert first[0].receive_seq == 1
    assert second[0].receive_seq == 2
    # 两个请求可分别按 request_id 查询。
    first_members = repo.get_request(first[0].request_id, "op")
    second_members = repo.get_request(second[0].request_id, "op")
    assert [c.command.command_id for c in first_members] == [first[0].command_id]
    assert [c.command.command_id for c in second_members] == [second[0].command_id]
    # 仓储接口不再暴露任何调用方幂等键能力。
    assert not hasattr(repo, "find_idempotent")
    import inspect

    assert "idempotency_key" not in inspect.signature(BufferedJournal.accept).parameters


def test_sequence_survives_reopen(tmp_path: Path) -> None:
    path = tmp_path / "safe.db"
    first = SafetyStore(path)
    try:
        seed_accept(first, [_spec(), _spec(point="q")], caller_id="op")
    finally:
        first.close()
    second = SafetyStore(path)
    try:
        assert second.latest_receive_seq() == 2
        assert seed_accept(second, [_spec()], caller_id="op")[0].receive_seq == 3
    finally:
        second.close()


def test_buffered_admission_reserves_terminal_event_capacity() -> None:
    buffer = BufferedJournal(maximum_events=2)
    buffer.accept([_spec()], caller_id="operator", request_id="req-capacity-1")
    with pytest.raises(OverflowError, match="persistence queue full"):
        buffer.accept([_spec()], caller_id="operator", request_id="req-capacity-2")


def test_flock_rejects_second_process_owner(tmp_path: Path) -> None:
    db = tmp_path / "locked.db"
    first = SafetyStore(db)
    try:
        with pytest.raises(RepositoryError, match="owned by another process"):
            SafetyStore(db)
    finally:
        first.close()


def test_pragmas_and_schema_on_real_database_file(tmp_path: Path) -> None:
    db = tmp_path / "p.db"
    repository = SafetyStore(db)
    try:
        raw = sqlite3.connect(db)
        try:
            assert raw.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
            assert raw.execute("PRAGMA synchronous").fetchone()[0] == 2  # FULL
            names = {
                row[0] for row in raw.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            assert {"safety", "repository_meta", "command_task", "task_receipt"} == names
            assert "idempotency_keys" not in names
        finally:
            raw.close()
    finally:
        repository.close()


def test_metrics_report_accepted_and_terminal_counts(repo: SafetyStore) -> None:
    first = seed_accept(repo, [_spec()], caller_id="op")[0]
    seed_transition(repo, first.command_id, CommandState.CONNECTING)
    seed_transition(repo, first.command_id, CommandState.EXECUTING)
    seed_transition(
        repo,
        first.command_id,
        CommandState.SUCCEEDED,
        outcome=CommandOutcome.CONFIRMED_SUCCESS,
    )
    seed_accept(repo, [_spec(point="b")], caller_id="op")
    metrics = repo.metrics()
    assert repo._db.execute(
        "SELECT state,count(*) FROM safety GROUP BY state ORDER BY state"
    ).fetchall() == [("ACCEPTED", 1), ("SUCCEEDED", 1)]
    assert metrics.used_bytes > 0


async def test_command_control_maps_service_boundaries(
    tmp_path: Path, sqlite_writer: ThreadPoolExecutor
) -> None:
    from commander.application.persistence import BufferedJournal, PersistenceWorker

    repo = sqlite_writer.submit(lambda: SafetyStore(tmp_path / "ctrl.db")).result()
    buffer = BufferedJournal()
    worker = PersistenceWorker(buffer, repo, sqlite_writer, interval=0.02, batch_size=500)
    worker.start()
    try:
        control = CommandControl(repo, sqlite_writer, buffer)
        command = (await control.accept([_spec()], caller_id="op", request_id="req-boundary-1"))[0]
        await control.connecting(command.command_id)
        await control.executing(command.command_id)
        await control.complete(
            command.command_id,
            CommandState.UNKNOWN,
            outcome=CommandOutcome.UNKNOWN,
            error_code="WRITE_TIMEOUT",
        )
        # T1/T2/T3 在内存同步生效，调用方立即查询。
        result = _must(await control.get_command(command.command_id))
        assert result.state is CommandState.UNKNOWN
        assert result.error_code == "WRITE_TIMEOUT"
        assert await worker.stop(timeout=5.0)
        # 排空后持久层投影一致（UNKNOWN 终态事件落盘）。
        durable = sqlite_writer.submit(repo.get, command.command_id).result()
        assert durable is not None
        assert durable.state is CommandState.UNKNOWN
        assert durable.error_code == "WRITE_TIMEOUT"
    finally:
        sqlite_writer.submit(repo.close).result()


async def test_control_accept_times_out_fail_closed_when_writer_blocked(
    tmp_path: Path, sqlite_writer: ThreadPoolExecutor
) -> None:
    """v1_22 RR-01：T1 必须先 durable，writer 不可用时受理在门禁超时后 fail-closed。

    唯一 writer 线程被占死时，wait_persisted 不可能完成；accept 在
    accept_timeout 处抛 TimeoutError，并在内存留下保守 INTERRUPTED/NOT_SENT
    （PERSISTENCE_TIMEOUT）终态。调用方拿不到 accepted 受理，也就无法
    调度任何现场 I/O——取代旧契约“T1 内存同步、不等 SQLite”。
    """
    import threading

    from commander.application.persistence import BufferedJournal

    repo = sqlite_writer.submit(lambda: SafetyStore(tmp_path / "cancel.db")).result()
    release = threading.Event()
    sqlite_writer.submit(lambda: release.wait(2.0))  # 占住唯一 writer 线程
    buffer = BufferedJournal()
    try:
        control = CommandControl(repo, sqlite_writer, buffer, accept_timeout=0.3)
        started = time.perf_counter()
        with pytest.raises(TimeoutError):
            await control.accept([_spec()], caller_id="op", request_id="req-boundary-2")
        elapsed = time.perf_counter() - started
        assert 0.3 <= elapsed < 1.0
        # 保守终态已写入内存缓冲（writer 恢复后随 worker 落盘）。
        pending_ids = {event.command.command_id for event in buffer.pending_batch(500)}
        cached = [buffer.get_cached(cid) for cid in pending_ids]
        assert len(cached) == 1
        assert cached[0] is not None
        assert cached[0].state is CommandState.INTERRUPTED
        assert cached[0].outcome is CommandOutcome.NOT_SENT
        assert cached[0].error_code == "PERSISTENCE_TIMEOUT"
    finally:
        release.set()
        sqlite_writer.submit(repo.close).result()


def test_dispatch_evidence_preserves_first_native_write_across_restart(tmp_path: Path) -> None:
    from datetime import timedelta

    path = tmp_path / "dispatch.db"
    buffer = BufferedJournal(initial_sequence=0)
    (command,) = buffer.accept([_spec()], caller_id="op", request_id="req")
    key = command.command_id
    instant = command.received_at + timedelta(microseconds=1)
    buffer.record_dispatch(key, command.received_at, None)
    assert _must(buffer.get_cached(key)).dispatched_at is None
    buffer.transition(key, CommandState.CONNECTING)
    buffer.transition(key, CommandState.EXECUTING)
    buffer.record_dispatch(key, instant, None)
    buffer.record_dispatch(key, instant + timedelta(seconds=1), None)
    buffer.transition(key, CommandState.UNKNOWN, outcome=CommandOutcome.UNKNOWN)
    assert _must(buffer.get_cached(key)).dispatched_at == instant
    repository = SafetyStore(path)
    try:
        repository.save(buffer.pending_batch(500))
    finally:
        repository.close()
    reopened = SafetyStore(path)
    try:
        result = _must(reopened.get(key))
        assert result.state is CommandState.UNKNOWN
        assert result.dispatched_at == instant
    finally:
        reopened.close()


def test_only_complete_expired_groups_can_be_reused(repo: SafetyStore) -> None:
    a, b = seed_accept(repo, [_spec(), _spec(point="q")], caller_id="op")
    seed_transition(repo, a.command_id, CommandState.EXECUTING)
    seed_transition(
        repo, a.command_id, CommandState.SUCCEEDED, outcome=CommandOutcome.CONFIRMED_SUCCESS
    )
    repo._db.execute("UPDATE safety SET until_ms=0")
    seed_accept(repo, [_spec()], caller_id="op")
    assert len(repo.get_request(a.request_id, "op")) == 2
    repo.recover()
    assert repo.unknown_commands_for_device(b.spec.device_id)
    assert len(repo.get_request(a.request_id, "op")) == 2
    ids = repo.unknown_commands_for_device(b.spec.device_id)
    repo.commit_settlement(b.spec.device_id, ids)
    repo._db.execute("UPDATE safety SET until_ms=0")
    seed_accept(repo, [_spec()], caller_id="op")
    assert not repo.get_request(a.request_id, "op")
