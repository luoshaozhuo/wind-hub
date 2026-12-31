"""停机与最后一笔在途查询竞争时仍应交付原周期的结果。"""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from contracts import commander_pb2 as cmd
from contracts import energy_manager_pb2 as em
from energy_manager.application.dto.commander import CommandBinding, TrackedRequest
from energy_manager.infrastructure.cycle_runner import EnergyCycleRunner

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.asyncio
@pytest.mark.parametrize("settled", [True, False])
async def test_stop_publishes_pending_query_exactly_once(settled: bool) -> None:
    engine = Mock()
    engine.config_hash.return_value = "revision"
    ready = asyncio.Event()
    state = "SUCCEEDED" if settled else "UNKNOWN"
    tracked = TrackedRequest(
        "req", ("cycle",), ("wtg",), True, state, settled, ("power",), ("child",), "revision"
    )
    result = cmd.GetRequestResultResponse(request_id="req", state=state, io_settled=settled)
    result.commands.add(
        device_id="wtg",
        point_id="power",
        command_id="child",
        io_settled=settled,
        state=state,
        outcome="CONFIRMED_SUCCESS" if settled else "UNKNOWN",
    )
    client = Mock(unresolved=frozenset({"req"}), isolated_devices=None)

    async def query():
        await ready.wait()
        if settled:
            client.unresolved = frozenset()
        return ((tracked, result),)

    client.poll_unresolved = AsyncMock(side_effect=query)
    watch = AsyncMock()
    watch.has_subscribers = lambda topic: True
    runner = EnergyCycleRunner(
        engine=engine,
        inputs=Mock(),
        mode_signals=Mock(),
        commander=client,
        commands=(CommandBinding("wtg", "p", "power", "revision", "kW"),),
        farm_id="farm",
        watch=watch,
        targets=Mock(),
    )
    assert not await runner._cycle._dispatcher.query_due(now_monotonic=1)
    assert runner._cycle.busy
    ready.set()
    await runner.stop()
    await runner.stop()
    client.poll_unresolved.assert_awaited_once()
    watch.publish.assert_awaited_once()
    topic, frame, revision = watch.publish.await_args.args
    assert (topic, revision, frame.request_id, frame.cycle_id) == (
        "energy_manager.control_execution",
        "revision",
        "req",
        "cycle",
    )
    assert frame.progress == (
        em.COMMAND_PROGRESS_APPLIED if settled else em.COMMAND_PROGRESS_UNKNOWN
    )
    assert frame.items[0].io_settled == settled
    if not settled:
        engine.isolate_devices.assert_not_called()
        assert client.unresolved == frozenset({"req"})
    assert frame.items[0].command_id == "child"


@pytest.mark.asyncio
async def test_missing_snapshot_retains_read_interval_and_skipped_slot(monkeypatch) -> None:
    """失去输入时不补发，保留读前、读后及本次执行证据。"""
    import time

    from energy_manager.infrastructure import cycle_runner

    engine = Mock()
    engine.missed_slots.return_value = {"control": 1}
    engine.control_deadline.return_value = time.monotonic() + 0.2
    runner = EnergyCycleRunner(
        engine=engine,
        inputs=Mock(),
        mode_signals=Mock(),
        commander=Mock(),
        commands=(CommandBinding("wtg", "p", "power", "revision", "kW"),),
        farm_id="farm",
        watch=AsyncMock(),
        targets=Mock(),
    )
    from core.configuration.record_catalog import Task

    receiver = Mock(devices=())
    monkeypatch.setattr(cycle_runner.records, "_current", receiver)
    runner._read_snapshot = AsyncMock(return_value=None)
    runner._ingest_snapshot = Mock()
    decision = Mock(
        at_ns=1,
        request="",
        reason="SAFETY_BLOCKED",
        failure=None,
        slot={"slot_index": 2455, "skipped_before": 1},
    )

    async def execute(**kwargs):
        assert kwargs["inhibit_dispatch"]
        runner._stop.set()
        return Mock(
            decisions=(decision,),
            farm_samples={},
            current_request="",
            errors=(),
            channels=(),
            late_receipts=(),
            dispatched=None,
            queried=(),
            publish_farm=False,
        )

    runner._cycle = Mock(execute=execute)
    runner._cycle.next_due.return_value = 0
    await asyncio.wait_for(runner._loop(), timeout=1)
    receiver.submit.assert_called_once()
    start, values, _ = receiver.submit.call_args.args
    layout = Task(role="energy-manager", task=1, revision="r").layout()
    detail = layout.decode(layout.encode(start, 1, start, values))
    assert detail["slot_index"] == 2455
    assert detail["skipped_before"] == 1 and detail["snapshot_unavailable"]
    assert detail["wake_ns"] <= detail["snapshot_start_ns"] <= detail["snapshot_end_ns"]
    assert detail["snapshot_end_ns"] <= detail["execute_start_ns"] <= detail["execute_end_ns"]
