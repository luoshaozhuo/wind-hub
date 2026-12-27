"""EventRepository 组件测试：真实 SQLite（WAL/FULL），不模拟数据库。"""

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
from commander.infrastructure.persistence.event_repository import (
    EventRepository,
    RepositoryError,
)
from core.domain.sample_value import WritableScalar

from ..seed_events import seed_accept, seed_transition

pytestmark = pytest.mark.module


def _spec(
    device: str = "WT01", point: str = "setpoint", value: WritableScalar = 12.5
) -> CommandSpec:
    return CommandSpec(device, point, value, "ref-abc")


def _must(result: CommandResult | None) -> CommandResult:
    assert result is not None
    return result


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[EventRepository]:
    repository = EventRepository(tmp_path / "commander.db", retention_seconds=1800)
    yield repository
    repository.close()


def test_accept_persists_batch_with_shared_request_and_ordered_seq(repo: EventRepository) -> None:
    accepted = seed_accept(
        repo,
        [_spec(point="a"), _spec(point="b")],
        caller_id="operator-1",
        operator_id="human",
        trace_id="trace-1",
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


def test_rejects_empty_batch_and_blank_caller(repo: EventRepository) -> None:
    with pytest.raises(ValueError):
        seed_accept(repo, [], caller_id="x")
    with pytest.raises(ValueError):
        seed_accept(repo, [_spec()], caller_id=" ")


def test_full_lifecycle_events_and_terminal_once(repo: EventRepository) -> None:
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


def test_illegal_transition_rolls_back_and_keeps_repository_usable(repo: EventRepository) -> None:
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
    assert _must(repo.get(command.command_id)).state is CommandState.CONNECTING


def test_recover_all_unfinished_commands_are_conservatively_unknown(
    repo: EventRepository,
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
    first = EventRepository(db)
    command = seed_accept(first, [_spec()], caller_id="op")[0]
    seed_transition(first, command.command_id, CommandState.CONNECTING)
    seed_transition(first, command.command_id, CommandState.EXECUTING)
    first.close()

    second = EventRepository(db)
    try:
        recovered = second.recover()
        assert recovered == (command.command_id,)
        result = _must(second.get(command.command_id))
        assert result.state is CommandState.UNKNOWN
        assert result.outcome is CommandOutcome.UNKNOWN
    finally:
        second.close()


def test_each_submission_creates_fresh_request_per_rr02(repo: EventRepository) -> None:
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


def _append_event(
    *,
    event_id: str,
    command_id: str,
    receive_seq: int,
    event_type: str = "ACCEPTED",
    state: str = "ACCEPTED",
) -> dict[str, object]:
    fields: dict[str, object] = {
        "event_id": event_id,
        "command_id": command_id,
        "event_type": event_type,
        "occurred_at": "2026-11-01T00:00:00+00:00",
        "state": state,
    }
    if event_type == "ACCEPTED":
        fields.update(
            request_id=f"req-{command_id}",
            caller_id="op",
            device_id="WT01",
            point_id="p",
            requested_value="1.0",
            config_reference="ref",
            receive_seq=receive_seq,
        )
    return fields


def test_append_events_upserts_receive_seq_on_fresh_database(tmp_path: Path) -> None:
    """write-behind 首写全新库：receive_seq 行必须被创建，重启后序号不得归零。"""
    db = tmp_path / "wb.db"
    first = EventRepository(db)
    try:
        first.append_events(
            [
                _append_event(event_id="e1", command_id="c1", receive_seq=1),
                _append_event(event_id="e3", command_id="c3", receive_seq=3),
            ]
        )
        assert first.latest_receive_seq() == 3
    finally:
        first.close()

    second = EventRepository(db)
    try:
        # 重开库（模拟进程重启）：BufferedJournal 的 initial_sequence 必须从 3 续接。
        assert second.latest_receive_seq() == 3
        # worker 重试/乱序批次不得让高水位回退。
        second.append_events([_append_event(event_id="e2", command_id="c2", receive_seq=2)])
        assert second.latest_receive_seq() == 3
        second.append_events([_append_event(event_id="e4", command_id="c4", receive_seq=4)])
        assert second.latest_receive_seq() == 4
    finally:
        second.close()


def test_outbox_pending_mark_and_failure_attempts(repo: EventRepository) -> None:
    command = seed_accept(repo, [_spec()], caller_id="op")[0]
    seed_transition(repo, command.command_id, CommandState.CONNECTING)
    pending = repo.pending_events(100)
    assert [event["event_type"] for event in pending] == ["ACCEPTED", "CONNECTING"]
    assert all(event["publish_state"] == "PENDING" for event in pending)
    accepted_event = pending[0]
    assert accepted_event["event_id"]
    assert "publish_state" in accepted_event  # 发箱前由 publisher 剥离
    repo.record_publish_failure(accepted_event["event_id"])
    repo.record_publish_failure(accepted_event["event_id"])
    still_pending = repo.pending_events(100)
    assert still_pending[0]["attempts"] == 2
    repo.mark_published(accepted_event["event_id"])
    remaining = repo.pending_events(100)
    assert [event["event_id"] for event in remaining] == [pending[1]["event_id"]]
    # 幂等标记。
    repo.mark_published(accepted_event["event_id"])


def test_cleanup_keeps_unpublished_or_unfinished_requests(tmp_path: Path) -> None:
    repo = EventRepository(tmp_path / "c.db", retention_seconds=0)
    try:
        old = seed_accept(repo, [_spec(point="old")], caller_id="op")[0]
        seed_transition(repo, old.command_id, CommandState.CONNECTING)
        seed_transition(repo, old.command_id, CommandState.EXECUTING)
        seed_transition(
            repo,
            old.command_id,
            CommandState.SUCCEEDED,
            outcome=CommandOutcome.CONFIRMED_SUCCESS,
        )
        # 终态但审计未发布：不得清理。
        unpublished = seed_accept(repo, [_spec(point="unpub")], caller_id="op")[0]
        seed_transition(repo, unpublished.command_id, CommandState.CONNECTING)
        seed_transition(repo, unpublished.command_id, CommandState.EXECUTING)
        seed_transition(
            repo,
            unpublished.command_id,
            CommandState.FAILED,
            outcome=CommandOutcome.CONFIRMED_FAILURE,
        )
        # 未完成：不得清理。
        pending = seed_accept(repo, [_spec(point="pending")], caller_id="op")[0]
        time.sleep(0.01)
        for event in repo.pending_events(100):
            if event["command_id"] == old.command_id:
                repo.mark_published(event["event_id"])
        # old 请求所有事件（含 COMPLETED）都已发布。
        deleted = repo.cleanup()
        assert deleted == 1
        assert repo.get(old.command_id) is None
        assert repo.get(unpublished.command_id) is not None
        assert repo.get(pending.command_id) is not None
    finally:
        repo.close()


def test_buffered_admission_reserves_terminal_event_capacity() -> None:
    buffer = BufferedJournal(maximum_events=4)
    buffer.accept([_spec()], caller_id="operator", request_id="req-capacity-1")
    with pytest.raises(OverflowError, match="persistence queue full"):
        buffer.accept([_spec()], caller_id="operator", request_id="req-capacity-2")


def test_flock_rejects_second_process_owner(tmp_path: Path) -> None:
    db = tmp_path / "locked.db"
    first = EventRepository(db)
    try:
        with pytest.raises(RepositoryError, match="owned by another process"):
            EventRepository(db)
    finally:
        first.close()


def test_pragmas_and_schema_on_real_database_file(tmp_path: Path) -> None:
    db = tmp_path / "p.db"
    repository = EventRepository(db)
    try:
        raw = sqlite3.connect(db)
        try:
            assert raw.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
            assert raw.execute("PRAGMA synchronous").fetchone()[0] == 2  # FULL
            names = {
                row[0] for row in raw.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            assert {"command_events", "repository_meta"} <= names
            assert "idempotency_keys" not in names
        finally:
            raw.close()
    finally:
        repository.close()


def test_metrics_report_accepted_and_terminal_counts(repo: EventRepository) -> None:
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
    assert metrics.accepted_total == 2
    assert dict(metrics.terminal_counts).get("SUCCEEDED") == 1
    assert metrics.pending_events >= 3
    assert metrics.used_bytes > 0


async def test_command_control_maps_service_boundaries(
    tmp_path: Path, sqlite_writer: ThreadPoolExecutor
) -> None:
    from commander.application.persistence import BufferedJournal, PersistenceWorker

    repo = sqlite_writer.submit(
        lambda: EventRepository(tmp_path / "ctrl.db", retention_seconds=1800)
    ).result()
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

    repo = sqlite_writer.submit(
        lambda: EventRepository(tmp_path / "cancel.db", retention_seconds=1800)
    ).result()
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
        pending_ids = {event["command_id"] for event in buffer.snapshot(500)}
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
    buffer.record_dispatch(key, command.received_at)
    assert _must(buffer.get_cached(key)).dispatched_at is None
    buffer.transition(key, CommandState.CONNECTING)
    buffer.transition(key, CommandState.EXECUTING)
    buffer.record_dispatch(key, instant)
    buffer.record_dispatch(key, instant + timedelta(seconds=1))
    buffer.transition(key, CommandState.UNKNOWN, outcome=CommandOutcome.UNKNOWN)
    assert _must(buffer.get_cached(key)).dispatched_at == instant
    repository = EventRepository(path, retention_seconds=1800)
    try:
        repository.append_events(buffer.snapshot(500))
    finally:
        repository.close()
    reopened = EventRepository(path, retention_seconds=1800)
    try:
        result = _must(reopened.get(key))
        assert result.state is CommandState.UNKNOWN
        assert result.dispatched_at == instant
    finally:
        reopened.close()


@pytest.mark.parametrize("confirmed", [False, True])
def test_feedback_is_append_only_and_separate_from_protocol(
    tmp_path: Path, confirmed: bool
) -> None:
    from dataclasses import replace
    from datetime import timedelta

    from commander.domain.command import Feedback

    path = tmp_path / "feedback.db"
    buffer = BufferedJournal(task_ids={"WT01": "cmd-task"})
    (command,) = buffer.accept(
        [replace(_spec(), operation_id="op")], caller_id="web_operator", request_id="test"
    )
    key = command.command_id
    sent = command.received_at
    buffer.transition(key, CommandState.EXECUTING)
    buffer.record_dispatch(key, sent)
    buffer.transition(key, CommandState.SUCCEEDED, outcome=CommandOutcome.CONFIRMED_SUCCESS)
    repo = EventRepository(path, retention_seconds=0)
    try:
        repo.append_events(buffer.snapshot(100))
        for event in repo.pending_events():
            repo.mark_published(event["event_id"])
        assert repo.cleanup() == 0
        with pytest.raises(RepositoryError):
            repo.append_feedback(key, Feedback("CONFIRMED", sent, 12.5, 0.1))
        repo.append_feedback(key, Feedback("PENDING", sent + timedelta(milliseconds=1), 3.0, 0.1))
    finally:
        repo.close()
    repo = EventRepository(path, retention_seconds=0)
    try:
        assert repo.feedback_pending("", 16) == (repo.get(key),)
        decision = (
            Feedback("CONFIRMED", sent + timedelta(milliseconds=2), 12.5, 0.1)
            if confirmed
            else Feedback("TIMEOUT", tolerance=0.1)
        )
        repo.append_feedback(key, decision)
        repo.append_feedback(key, decision)
        evidence = repo.feedback(key)
        assert evidence and evidence.state == decision.state
        assert evidence.value == (12.5 if confirmed else 3.0)
        assert _must(repo.get(key)).state is CommandState.SUCCEEDED
        assert not repo.feedback_pending("", 16)
        assert [e["event_type"] for e in repo.pending_events()] == ["FEEDBACK", "FEEDBACK"]
        assert repo.cleanup() == 0
        for event in repo.pending_events():
            repo.mark_published(event["event_id"])
        assert repo.cleanup() == 1
    finally:
        repo.close()


@pytest.mark.parametrize(
    "point,delay,confirm,expected",
    [
        ("setpoint", 50, True, "SUPERSEDED"),
        ("setpoint", 20, True, "SUPERSEDED"),
        ("setpoint", 99, True, "SUPERSEDED"),
        ("setpoint", 101, True, "SUPERSEDED"),
        ("setpoint", 300, True, "SUPERSEDED"),
        ("setpoint", 1000, True, "TIMEOUT"),
        ("setpoint", 100, True, "SUPERSEDED"),
        ("setpoint", 150, True, "SUPERSEDED"),
        ("other", 50, True, "TIMEOUT"),
        ("setpoint", 1100, True, "TIMEOUT"),
        ("setpoint", 50, False, "SUPERSEDED"),
        ("setpoint", 500, False, "TIMEOUT"),
    ],
)
def test_feedback_supersession_at_same_address_before_send(
    monkeypatch, repo, point, delay, confirm, expected
):
    from datetime import timedelta

    from commander.domain.command import Feedback

    buffer = BufferedJournal(task_ids={"WT01": "cmd-task"})
    (first,) = buffer.accept([_spec()], caller_id="gateway", request_id="one")
    sent = first.received_at

    def dispatch(key, stamp):
        buffer.transition(key, CommandState.EXECUTING)
        buffer.record_dispatch(key, stamp)
        buffer.transition(key, CommandState.SUCCEEDED, outcome=CommandOutcome.CONFIRMED_SUCCESS)

    dispatch(first.command_id, sent)
    (second,) = buffer.accept(
        [_spec(point=point, value=12.5)], caller_id="gateway", request_id="two"
    )
    later = sent + timedelta(milliseconds=delay)
    snapshot = buffer.snapshot(100)
    repo.append_events(snapshot)
    buffer.confirm(len(snapshot))
    later = repo.get(first.command_id).completed_at + timedelta(milliseconds=delay)
    monkeypatch.setattr(
        "commander.infrastructure.persistence.event_repository.utc_now", lambda: later
    )
    repo.close_observation("WT01", point, second.command_id)
    if point == "setpoint":
        assert repo.feedback(first.command_id).state == expected
    dispatch(second.command_id, later)
    repo.append_events(buffer.snapshot(100))
    if confirm:
        repo.append_feedback(
            second.command_id, Feedback("CONFIRMED", later + timedelta(milliseconds=1), 12.5)
        )
    repo.append_feedback(
        first.command_id,
        Feedback("TIMEOUT", reason="value_mismatch", deadline=sent + timedelta(seconds=1)),
    )
    evidence = repo.feedback(first.command_id)
    assert evidence.state == expected and evidence.value is None
    assert evidence.reason == (
        second.command_id
        if expected == "SUPERSEDED"
        else ("outside_window" if point == "setpoint" else "value_mismatch")
    )


@pytest.mark.parametrize(
    "state,outcome",
    [
        (CommandState.UNKNOWN, CommandOutcome.UNKNOWN),
        (CommandState.FAILED, CommandOutcome.CONFIRMED_FAILURE),
        (CommandState.SUCCEEDED, CommandOutcome.CONFIRMED_SUCCESS),
    ],
)
def test_same_value_cannot_establish_automatic_execution(repo, state, outcome):
    from datetime import timedelta

    from commander.domain.command import Feedback

    journal = BufferedJournal(task_ids={"WT01": "cmd-task"})
    (command,) = journal.accept([_spec()], caller_id="energy_manager", request_id="same")
    key = command.command_id
    journal.transition(key, CommandState.EXECUTING)
    journal.record_dispatch(key, command.received_at)
    journal.transition(key, state, outcome=outcome)
    repo.append_events(journal.snapshot(100))
    result = repo.get(key)
    stamp = result.completed_at + timedelta(milliseconds=2)
    if state == CommandState.SUCCEEDED:
        stamp = result.completed_at - timedelta(microseconds=1)
    with pytest.raises(RepositoryError, match="prior successful completion"):
        repo.append_feedback(key, Feedback("CONFIRMED", stamp, 12.5))
    assert repo.feedback(key) is None
