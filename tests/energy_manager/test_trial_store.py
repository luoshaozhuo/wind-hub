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
