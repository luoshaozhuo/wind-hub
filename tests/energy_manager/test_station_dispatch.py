"""站级 P/Q 控制槽的候选竞争回归。"""

import asyncio
from dataclasses import replace
from unittest.mock import Mock

import pytest

from energy_manager.application.dto.commander import (
    SubmissionTrace,
    TrackedRequest,
    submission_trace,
)
from energy_manager.application.dto.control_input import (
    ControlInput,
    Mode,
    ModeAuthorization,
    Source,
)
from energy_manager.application.services.control_cycle import (
    ActiveConfig,
    CalculationConfig,
    ControlCalculator,
)
from energy_manager.application.services.control_engine import (
    CandidateSupersededError,
    ControlEngine,
    EngineSettings,
)
from energy_manager.application.services.farm_power import PowerSource
from energy_manager.application.services.mode_signals import ModeSignalBank, ModeSignalConfig
from energy_manager.application.services.runtime_slots import TaskSchedule
from energy_manager.application.use_cases.command_dispatch import CommandDispatchUseCase
from energy_manager.application.use_cases.control_cycle import ControlCycleUseCase
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.services.allocation_planner import AllocationSettings
from energy_manager.domain.services.control_law import ControllerParameters, Law
from energy_manager.domain.services.power_allocation import AllocationStrategy
from energy_manager.domain.value_objects.device import DispatchPolicy, Sample
from tests.energy_manager.test_p0_regressions import _definition, _state

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _station(n: int, source: PowerSource = PowerSource.GRADIENT):
    modes = (Mode.AGC, Mode.AVC)
    inputs = ControlInputManager(
        tuple(ModeAuthorization(m, True, Source.GRPC, 1, 1) for m in modes),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes=dict.fromkeys(modes, True),
    )
    defs = tuple(
        replace(_definition(str(i)), dispatch_q=DispatchPolicy.PARTICIPATE) for i in range(10)
    )
    for i, d in enumerate(defs):
        for m in modes:
            inputs.set_device_enabled(d.device_id, m.channel, i < n)
    schedule = TaskSchedule(0.2, 2)
    policies = {
        (m, m.channel, d): AllocationSettings(AllocationStrategy.EQUAL_POWER, 0.01)
        for m in modes
        for d in ("up", "down")
    }
    engine = ControlEngine(
        settings=EngineSettings(ActiveConfig("a" * 64, 10), schedule, defs, policies, {}, source),
        inputs=inputs,
        calculator=ControlCalculator(
            tuple(CalculationConfig(m, Law.DIRECT, ControllerParameters(kp=1.0)) for m in modes)
        ),
        monotonic_anchor=0,
    )

    def refresh(now):
        for m, k, v in [(Mode.AGC, "absolute", 250.0), (Mode.AVC, "reactive", -4.0)]:
            inputs.accept(ControlInput(m, Source.GRPC, k, v, now, now + 1), now=now)

    return engine, inputs, defs, refresh


async def run_station(n: int, fault: str):
    engine, inputs, defs, refresh = _station(n)
    remote = Mock(unresolved=frozenset(), isolated_devices=frozenset())
    accepted = []
    failures = []

    async def submit(joint, bindings, *, now_utc):
        trace = submission_trace.get()
        trace.enter("REVALIDATE")
        await asyncio.sleep(0)
        if fault and abs(t - 51.001) < 0.0001:
            refresh(now_utc + 0.002)
            if fault == "revoke":
                inputs.set_device_enabled("0", "p", False)
                inputs.set_device_enabled("0", "p", True)
            if fault == "offline":
                engine.ingest("0", "comm_state_rep", Sample(False, now_utc + 0.002, "GOOD", 1))
            if fault == "journal":
                trace.enter("JOURNAL")
            if fault == "error":
                raise RuntimeError("ordinary failure")
        engine.validate_submission(joint, now_utc + 0.003)
        trace.rpc_started = True
        accepted.append(
            (
                round(t, 2),
                sum(int(x.p_set is not None) + int(x.q_set is not None) for x in joint.setpoints),
            )
        )
        remote.unresolved = frozenset({"req"})
        return TrackedRequest(str(t), (), (), True, "ACCEPTED", False, (), (), joint.config_hash)

    async def poll():
        await asyncio.sleep(0)
        remote.unresolved = frozenset()
        return ()

    remote.submit = submit
    remote.poll_unresolved = poll
    dispatch = CommandDispatchUseCase(engine, remote, ())
    for j in range(300):
        t = j / 5 + 0.001
        now = 1798462697 + t
        refresh(now)
        for d in defs:
            for role, s in _state(d, p_avail=50).signals.items():
                engine.ingest(d.device_id, role, Sample(s.value, now, "GOOD", 1))
            for role, v in (("q_meas", 0.0), ("q_enabled", True), ("q_external", False)):
                engine.ingest(d.device_id, role, Sample(v, now, "GOOD", 1))
        if fault == "offline":
            engine.ingest("0", "comm_state_rep", Sample(True, now, "GOOD", 1))
        await dispatch.query_due(now_monotonic=t)
        engine.tick_state(now_monotonic=t, now_utc=now)
        for ch in ("p", "q"):
            engine.tick_target(
                ch,
                now_monotonic=t,
                now_utc=now,
                sampled_at_s=now,
                measured={"p_filt": 200.0, "q_filt": 0.0},
            )
            engine.tick_allocation(ch, now_monotonic=t, now_utc=now)
        token = submission_trace.set(SubmissionTrace())
        try:
            await dispatch.submit_due(now_monotonic=t, now_utc=now)
            await asyncio.sleep(0)
            dispatch.collect_submission()
            await dispatch.query_due(now_monotonic=t + 0.01)
        except RuntimeError as exc:
            assert fault == "error" and str(exc) == "ordinary failure"
            failures.append(t)
        except CandidateSupersededError:
            failures.append(t)
        finally:
            submission_trace.reset(token)
    return accepted, failures


@pytest.mark.asyncio
@pytest.mark.parametrize("n", [9, 10])
@pytest.mark.parametrize("fault", ["", "refresh", "journal", "error", "revoke", "offline"])
async def test_station_dispatch_complete(n: int, fault: str) -> None:
    rows, errors = await run_station(n, fault)
    lost = fault in ("error", "revoke", "offline")
    assert errors == ([51.001] if lost else [])
    assert rows == [(j / 5, 2 * n) for j in range(300) if not lost or j != 255]
    assert sum(count for _, count in rows) == (300 - lost) * 2 * n


@pytest.mark.asyncio
async def test_expired_preflight_does_not_occupy_next_tick() -> None:
    engine = Mock()
    decision = engine.tick_send.return_value
    decision.deadline = 0.2
    remote = Mock(unresolved=frozenset())
    calls = []

    async def submit(joint, bindings, *, now_utc):
        if now_utc == 1:
            await asyncio.Event().wait()
        calls.append(now_utc)
        return Mock(accepted=True)

    remote.submit = submit
    dispatch = CommandDispatchUseCase(engine, remote, ())
    trace = SubmissionTrace()
    token = submission_trace.set(trace)
    try:
        assert await dispatch.submit_due(now_utc=1, now_monotonic=0) is None
        assert not dispatch.discard_expired(trace, 0.1999)
        assert dispatch.discard_expired(trace, 0.2)
        decision.deadline = 0.4
        assert await dispatch.submit_due(now_utc=1.2, now_monotonic=0.2)
        await dispatch.drain()
        assert calls == [1.2] and not dispatch.busy
    finally:
        submission_trace.reset(token)


async def test_completed_query_does_not_consume_next_poll():
    from unittest.mock import AsyncMock

    engine = Mock()
    remote = Mock(unresolved=frozenset({"unsettled"}), isolated_devices=frozenset())
    gate = asyncio.Event()

    async def poll():
        await gate.wait()
        return ()

    remote.poll_unresolved = AsyncMock(side_effect=poll)
    dispatch = CommandDispatchUseCase(engine, remote, ())
    await dispatch.query_due(now_monotonic=0)
    gate.set()
    await asyncio.sleep(0)
    await dispatch.query_due(now_monotonic=0.2)
    assert remote.poll_unresolved.await_count == 2
    await dispatch.drain()


async def test_prior_receipt_and_current_dispatch_retain_distinct_slots():
    remote = Mock(unresolved=frozenset(), pending_setpoints=())
    gate = asyncio.Event()
    workers = []
    ids = iter(("old", "current"))

    async def submit(*args, **kwargs):
        trace = submission_trace.get()
        workers.append(asyncio.current_task())
        trace.request_id = next(ids)
        trace.rpc_started = True
        await gate.wait()
        return Mock(accepted=True, request_id=trace.request_id)

    remote.submit = submit
    engine = Mock()
    engine.current_states.return_value = ()
    engine.control_evidence.side_effect = [{"slot_index": 4}, {"slot_index": 5}]
    engine.tick_send.return_value.deadline = 2
    inputs = Mock()
    inputs.selected.return_value = None
    usecase = ControlCycleUseCase(
        engine=engine,
        inputs=inputs,
        mode_signals=Mock(),
        commander=remote,
        commands=(),
        internal_modes=(),
        targets=Mock(),
    )
    first = await usecase.execute(now_utc=1, now_monotonic=1)
    assert first.decisions[0].reason == "SUBMITTING"
    assert first.decisions[0].slot["p"] == first.decisions[0].slot["q"] == "NO_INPUT"
    gate.set()
    await asyncio.sleep(0)
    second = await usecase.execute(now_utc=1.2, now_monotonic=1.2)
    assert [(d.slot["slot_index"], d.request, d.reason) for d in second.decisions] == [
        (4, "old", "SUBMITTED"),
        (5, "current", "SUBMITTING"),
    ]
    receipt, _ = await usecase.drain()
    assert receipt.request.request_id == "current"
    assert len(workers) == 2 and workers[0] is workers[1] and workers[0].done()


async def test_late_cycle_receipt_does_not_consume_next_slot():
    remote = Mock(unresolved=frozenset(), pending_setpoints=())
    gate = asyncio.Event()
    calls = []

    async def submit(*args, **kw):
        trace = submission_trace.get()
        trace.request_id = f"cycle-{len(calls)}"
        calls.append(trace.request_id)
        trace.rpc_started = True
        if len(calls) == 1:
            await gate.wait()
        return Mock(accepted=True, request_id=trace.request_id, dispatch_config_hash="revision")

    remote.submit = submit
    engine = Mock()
    engine.current_states.return_value = ()
    engine.control_evidence.side_effect = [{"slot_index": i} for i in range(3)]
    engine.tick_send.return_value.deadline = 2
    inputs = Mock()
    inputs.selected.return_value = None
    cycle = ControlCycleUseCase(
        engine=engine,
        inputs=inputs,
        mode_signals=Mock(),
        commander=remote,
        commands=(),
        internal_modes=(),
        targets=Mock(),
    )
    await cycle.execute(now_utc=1, now_monotonic=1)
    next_slot = await cycle.execute(now_utc=1.2, now_monotonic=1.2)
    assert calls == ["cycle-0", "cycle-1"]
    assert next_slot.dispatched.request.request_id == "cycle-1"
    gate.set()
    await asyncio.sleep(0)
    last = await cycle.execute(now_utc=1.4, now_monotonic=1.4)
    assert [(d.slot["slot_index"], d.request) for d in last.decisions] == [
        (0, "cycle-0"),
        (2, "cycle-2"),
    ]
    assert last.late_receipts[0].request.request_id == "cycle-0"
    assert not cycle.busy


@pytest.mark.parametrize("policy", list(PowerSource))
async def test_farm_feedback_failover_and_recovery(policy: PowerSource) -> None:
    """切换到较早的备用测量，丢失一台机组后恢复，核对逐轴命令及功率差额。"""
    engine, inputs, devices, refresh = _station(10, policy)
    remote = Mock(unresolved=frozenset(), isolated_devices=frozenset(), pending_setpoints=())
    issued = []
    events = []

    async def submit(joint, bindings, *, now_utc):
        engine.validate_submission(joint, now_utc + 0.003)
        trace = submission_trace.get()
        trace.rpc_started = True
        issued.extend(joint.setpoints)
        return TrackedRequest(
            str(now_utc), (), (), True, "ACCEPTED", False, (), (), joint.config_hash
        )

    async def poll():
        return ()

    remote.submit = submit
    remote.poll_unresolved = poll
    cycle = ControlCycleUseCase(
        engine=engine,
        inputs=inputs,
        commander=remote,
        record=lambda code, detail: events.append(code),
        commands=(),
        internal_modes=(),
        targets=Mock(),
        mode_signals=ModeSignalBank(
            tuple(ModeSignalConfig(m, 0, 0, 0, 0, 0) for m in (Mode.AGC, Mode.AVC))
        ),
    )
    for i in range(7):
        issued.clear()
        mono = 0.2 * i + 0.001
        now = 1798462697 + mono
        refresh(now)
        lost = i in (1, 2, 4)
        readings = {}
        for device in devices:
            if lost and device.device_id == "0":
                continue
            data = _state(device, p_avail=50).signals
            for role, item in data.items():
                readings[device.device_id, role] = Sample(item.value, now, "GOOD", 1)
            for role, value in (("q_meas", 0.0), ("q_enabled", True), ("q_external", False)):
                readings[device.device_id, role] = Sample(value, now, "GOOD", 1)
        readings["", "q_meas"] = Sample(0.0, now, "GOOD", 1)
        if i in (0, 1, 6):
            readings["", "p_meas"] = Sample(200.0, now, "GOOD", 1)
        if i in (1, 2):
            readings["", "p_substation_meas"] = Sample(195.0, now - 0.5, "GOOD", 1)
        cycle.replace_snapshot(readings)
        result = await cycle.execute(now_utc=now, now_monotonic=mono)
        await asyncio.sleep(0)
        assert not result.errors
        if lost:
            assert all(x.device_id != "0" for x in issued)
        count = 9 if lost else 10
        total = None
        if policy != PowerSource.SUM and i in (0, 1, 6):
            total = 200.0
        elif policy != PowerSource.SUM and i == 2:
            total = 195.0
        elif policy != PowerSource.MEASUREMENT and not lost:
            total = 200.0
        p = [x.p_set for x in issued if x.p_set is not None]
        assert len(p) == (count if total is not None else 0)
        if total is not None:
            assert sum(p) == pytest.approx(count * 20 + 250 - total, abs=0.01)
        assert sum(x.q_set is not None for x in issued) == (
            0 if lost and policy == PowerSource.SUM else count
        )
    await cycle.drain()
    assert "FARM_POWER_DEGRADED" in events
    assert "FARM_POWER_RESTORED" in events
