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
