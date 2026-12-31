"""Real on-disk trial transactions and cursor isolation across restarts."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em
from energy_manager.infrastructure.trial_store import TrialStore

pytestmark = [pytest.mark.module, pytest.mark.functional]


def plan() -> cfg.TrialPlan:
    result = cfg.TrialPlan(
        plan_id="p",
        device_ids=["a", "b"],
        channel=em.CONTROL_CHANNEL_P,
        algorithm_id="EQUAL",
        repeats=2,
        max_wait_ms=1000,
        hold_ms=100,
        recovery_ms=200,
        total_budget_ms=2600,
        enabled=True,
    )
    result.cases.add(step=3, unit="kW")
    return result


def start(key: str) -> em.TrialStart:
    request = em.TrialStart(
        farm_id="farm",
        request_id=key,
        plan_id="p",
        config_hash="rev",
        confirmed_device_ids=["b", "a"],
    )
    request.expires_at.FromDatetime(datetime.now(UTC) + timedelta(seconds=30))
    return request


@pytest.mark.asyncio
async def test_trial_replay_recovery_and_snapshot_cursor(tmp_path: Path) -> None:
    path = tmp_path / "trial.sqlite3"
    book = TrialStore(path, "farm")
    await book.call(book.open)
    try:
        request = start("a")
        with pytest.raises(RuntimeError):
            await book.call(book.start, "debug", request, plan(), "old", True)
        status = await book.call(book.start, "debug", request, plan(), "rev", True)
        request.confirmed_device_ids[:] = ["a", "b", "b"]
        assert await book.call(book.start, "debug", request, None, "new", False) == status
        request.confirmed_device_ids[:] = ["b"]
        with pytest.raises(FileExistsError):
            await book.call(book.start, "debug", request, plan(), "rev", True)
        with pytest.raises(RuntimeError):
            await book.call(book.start, "debug", start("concurrent"), plan(), "rev", True)
        abort = em.TrialAbort(
            request_id="stop", farm_id="farm", trial_id=status.trial_id, reason="operator"
        )
        stopping = await book.call(book.abort, "debug", abort)
        assert stopping.phase == "STOPPING"
        await book.call(book.transition, status.trial_id, "ABORTED")
        assert await book.call(book.abort, "debug", abort) == stopping
        selection = em.TrialPageRequest(farm_id="farm", page_size=1, trial_id=status.trial_id)
        assert not (await book.call(book.page, "reader", selection)).rounds
        active = await book.call(book.start, "debug", start("b"), plan(), "rev", True)
        await book.call(book.transition, active.trial_id, "APPLYING", "", b"entry", "cycle1")
        await book.call(book.transition, active.trial_id, "RECOVERING")
        await book.call(book.transition, active.trial_id, "WAITING")
        await book.call(book.transition, active.trial_id, "APPLYING", "", b"entry", "cycle2")
        selection.trial_id = active.trial_id
        page = await book.call(book.page, "reader", selection)
        assert page.next_cursor and not page.trials
        assert page.rounds[0].repeat_no == 1 and page.rounds[0].status.phase == "COMPLETED"
        selection.cursor = page.next_cursor
    finally:
        await book.close()
    book = TrialStore(path, "farm")
    await book.call(book.open)
    try:
        with pytest.raises(ValueError):
            await book.call(book.page, "other", selection)
        second = await book.call(book.page, "reader", selection)
        assert not second.next_cursor and second.rounds[0].repeat_no == 2
        assert second.rounds[0].status.phase == "APPLYING"
        lookup = em.TrialLookup(farm_id="farm", start_request_id="b")
        recovered = await book.call(book.get, lookup)
        assert recovered.phase == "UNRESOLVED" and recovered.recovery_state == "UNKNOWN"
        assert list(recovered.cycle_ids) == ["cycle2"]
        selection.ClearField("trial_id")
        with pytest.raises(ValueError):
            await book.call(book.page, "reader", selection)
        selection.ClearField("cursor")
        selection.page_size = 200
        trials = await book.call(book.page, "reader", selection)
        assert len(trials.trials) == 2 and not trials.rounds
        lookup.farm_id = "foreign"
        with pytest.raises(PermissionError):
            await book.call(book.get, lookup)
    finally:
        await book.close()


@pytest.mark.asyncio
async def test_history_retention_across_restart(tmp_path: Path) -> None:
    from energy_manager.infrastructure.cycle_history import prune

    path = tmp_path / "history.sqlite3"
    day = 86_400_000
    book = TrialStore(path, "farm")
    await book.call(book.open)

    def seed() -> None:
        with book._db as db:
            for ident, phase, end in (
                ("a", "COMPLETED", day),
                ("b", "ABORTED", 2 * day),
                ("c", "UNRESOLVED", day),
                ("d", "WAITING", None),
            ):
                db.execute(
                    "INSERT INTO em_trial VALUES(?, 'farm','actor',?,'',X'','',?,0,?,'')",
                    (ident, ident, phase, end),
                )
                db.execute(
                    "INSERT INTO em_round VALUES(?,1,1,1,X'',X'',0,?,NULL,?,X'')",
                    (ident, end, phase),
                )
            for key, device, trial, feedback in [
                ("ordinary", "w", None, "{}"),
                ("pending", "w", None, None),
                ("linked", "w1", "a", "{}"),
                ("linked", "w2", "b", "{}"),
                ("unresolved", "w", "c", "{}"),
                ("open", "w", "d", "{}"),
            ]:
                db.execute(
                    "INSERT INTO em_cycle VALUES('i',?,?,?,?,0,'rev','r',NULL,'{}',?)",
                    (key, device, trial, 1 if trial else None, feedback),
                )

    def clean(at: int) -> set[str]:
        with book._db as db:
            prune(db, at)
            return {row[0] for row in db.execute("SELECT cycle_id FROM em_cycle")}

    try:
        await book.call(seed)
        assert "ordinary" in await book.call(clean, 30 * day - 1)
        assert "ordinary" not in await book.call(clean, 30 * day)
        assert "linked" in await book.call(clean, 367 * day - 1)

        # 移除人造的空试验快照，避免将非业务数据传给重启恢复器。
        def close_fixture() -> None:
            with book._db as db:
                db.execute("UPDATE em_trial SET end_ms=1,phase='UNRESOLVED' WHERE id='d'")

        await book.call(close_fixture)
    finally:
        await book.close()
    book = TrialStore(path, "farm")
    await book.call(book.open)
    try:
        assert await book.call(clean, 367 * day) == {"unresolved", "open", "pending"}
    finally:
        await book.close()


@pytest.mark.asyncio
async def test_cycle_write_settlement_queue_and_shutdown(tmp_path: Path) -> None:
    import asyncio
    import sqlite3
    import threading
    import time
    from contextlib import closing

    from energy_manager.infrastructure.cycle_history import Outcome, Summary, prune

    path = tmp_path / "cycles.sqlite3"
    book = TrialStore(path, "farm")
    await book.call(book.open)
    now = time.time_ns() // 1_000_000
    rows = tuple(
        Summary("i", axis, "w", now, "rev", "req", axis, 1.5, "allocated") for axis in ("p", "q")
    )
    errors: list[str] = []

    def report(scope: str, exc: Exception) -> None:
        errors.append(f"{scope}:{exc}")

    def outcome(state: str, settled: bool) -> Outcome:
        return Outcome("p", "w", "req", "id", "SUCCEEDED" if settled else "UNKNOWN", state, settled)

    gate = threading.Event()
    blocker = asyncio.create_task(book.call(gate.wait, 5))
    await asyncio.sleep(0)
    try:
        book.archive(rows, (), report)
        book.archive((), (outcome("UNKNOWN", False),), report)
        book.archive((), (outcome("CONFIRMED_SUCCESS", True),), report)
        book.archive((), (outcome("UNKNOWN", False),), report)
        for _ in range(29):
            book.archive(
                (), (Outcome("q", "w", "req", "q-id", "UNKNOWN", "UNKNOWN", False),), report
            )
        assert errors == ["cycle_archive:cycle archive full"]
    finally:
        gate.set()
        await blocker
        await book.close()
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("SELECT count(*) FROM em_cycle").fetchone() == (2,)
        assert db.execute(
            "SELECT command_id,json_extract(feedback,'$.outcome') "
            "FROM em_cycle WHERE cycle_id='p'"
        ).fetchone() == ("id", "CONFIRMED_SUCCESS")
        prune(db, now + 30 * 86_400_000)
        assert db.execute("SELECT cycle_id FROM em_cycle").fetchall() == [("q",)]
