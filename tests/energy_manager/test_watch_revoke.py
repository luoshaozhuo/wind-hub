"""EnergyManager EM-F1：Reload 撤销旧 Watch 授权代际后的订阅隔离。

Common 接口设计 §5.5.3 表 5-4 要求「权限撤销、订阅对象失权 → 不再发送失权对象
数据；PERMISSION_DENIED 结束流；不得静默扩大范围」。这些用例驱动真实 WatchHub，
验证撤销后代际的 Pending 帧不泄露、流以 PERMISSION_DENIED 终止、资源释放，以及
新订阅按新范围正常工作。
"""

from __future__ import annotations

import asyncio
from typing import Any

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import energy_manager_pb2 as energy
from energy_manager.infrastructure.adapters.inbound.watch_hub import WatchHub

pytestmark = [pytest.mark.unit, pytest.mark.functional]


class _AbortError(Exception):
    def __init__(self, code: grpc.StatusCode, details: str) -> None:
        super().__init__(details)
        self.code = code
        self.details = details


class _Context:
    def __init__(self) -> None:
        self._finished = False
        self.registered = asyncio.Event()

    async def send_initial_metadata(self, metadata: tuple[tuple[str, str], ...]) -> None:
        assert metadata == (("watch-ready", "1"),)
        assert not self.registered.is_set()
        self.registered.set()

    async def abort(self, code: grpc.StatusCode, details: str) -> None:
        raise _AbortError(code, details)

    def done(self) -> bool:
        return self._finished


def _hub() -> WatchHub:
    return WatchHub(runtime_instance_id="rt-1", queue_size=8, max_subscribers=8)


def _request(topic: str, filter_message: Any) -> common.WatchRequest:
    packed = __import__("google.protobuf.any_pb2", fromlist=["Any"]).Any()
    packed.Pack(filter_message)
    return common.WatchRequest(topic=topic, filter=packed)


def _allocation(*device_ids: str) -> energy.EnergyControlObservation:
    observation = energy.EnergyControlObservation()
    record = observation.allocation
    record.cycle_id = "cycle-1"
    record.channel = energy.CONTROL_CHANNEL_P
    for device_id in device_ids:
        record.device_states.add(device_id=device_id)
        record.allocations.add(device_id=device_id, p_set_kw=1.0)
    return observation


def _selector(hub: WatchHub, topic: str, selected: Any) -> asyncio.Queue[Any]:
    queue: asyncio.Queue[Any] = asyncio.Queue(maxsize=8)
    hub._listeners[topic].add(queue)  # noqa: SLF001
    hub._losses[queue] = 0  # noqa: SLF001
    hub._selectors[queue] = (topic, selected, "farm-a")  # noqa: SLF001
    return queue


async def _first_frame(stream: Any, timeout: float = 2.0) -> Any:
    return await asyncio.wait_for(stream.__anext__(), timeout=timeout)


async def _open_stream(hub: WatchHub, request: Any, context: Any, allowed: frozenset[str]):
    """Start the subscription generator so it registers, then let it block on its queue."""
    stream = hub.subscribe(
        request,
        context,
        allowed_farm="farm-a",
        allowed_devices=allowed,
        authorization_epoch=hub.authorization_epoch,
    )
    first = asyncio.create_task(stream.__anext__())
    await asyncio.wait_for(context.registered.wait(), timeout=2)
    return stream, first


@pytest.mark.asyncio
async def test_revoked_device_subscription_terminates_with_permission_denied() -> None:
    """撤销后旧 DEVICE 订阅必须以 PERMISSION_DENIED 终止。"""
    hub = _hub()
    request = _request(
        "energy_manager.device_control",
        energy.DeviceControlWatchFilter(
            scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
            device_ids=["dev-a"],
            include_inputs=True,
            include_output=True,
        ),
    )
    context = _Context()
    stream, first = await _open_stream(hub, request, context, frozenset({"dev-a", "dev-b"}))
    await hub.publish("energy_manager.device_control", _allocation("dev-a"), "b" * 64)
    frame = await asyncio.wait_for(first, timeout=2.0)
    assert frame.sequence == 1

    # 在旧授权下再入队一帧，然后撤销：这帧不得泄露。
    await hub.publish("energy_manager.device_control", _allocation("dev-a"), "c" * 64)
    await hub.revoke_subscriptions()

    with pytest.raises(_AbortError) as terminated:
        await _first_frame(stream)
    assert terminated.value.code == grpc.StatusCode.PERMISSION_DENIED
    await stream.aclose()


@pytest.mark.asyncio
async def test_pending_frames_never_escape_after_revocation() -> None:
    """撤销时刻队列中的 Pending 帧不得泄露给订阅者。"""
    hub = _hub()
    selected = energy.DeviceControlWatchFilter(
        scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
        device_ids=["dev-a"],
        include_inputs=True,
        include_output=True,
    )
    queue = _selector(hub, "energy_manager.device_control", selected)

    await hub.publish("energy_manager.device_control", _allocation("dev-a"), "d" * 64)
    await hub.publish("energy_manager.device_control", _allocation("dev-a"), "e" * 64)
    assert queue.qsize() == 2

    await hub.revoke_subscriptions()

    # 队列被清空，且 publish 不再向已撤销队列投递。
    assert queue.qsize() == 0
    await hub.publish("energy_manager.device_control", _allocation("dev-a"), "f" * 64)
    assert queue.qsize() == 0


@pytest.mark.asyncio
async def test_farm_subscription_is_revoked_the_same_way() -> None:
    hub = _hub()
    queue = _selector(
        hub, "energy_manager.farm_statistics", energy.FarmStatisticsWatchFilter(farm_id="farm-a")
    )
    mine = energy.FarmStatistics(farm_id="farm-a")
    mine.statistics.add(name="p_total_kw")
    await hub.publish("energy_manager.farm_statistics", mine, "a" * 64)
    assert queue.qsize() == 1

    await hub.revoke_subscriptions()
    assert queue.qsize() == 0
    await hub.publish("energy_manager.farm_statistics", mine, "a" * 64)
    assert queue.qsize() == 0


@pytest.mark.asyncio
async def test_control_execution_subscription_is_revoked_the_same_way() -> None:
    hub = _hub()
    selected = energy.ControlExecutionWatchFilter(farm_id="farm-a")
    queue = _selector(hub, "energy_manager.control_execution", selected)
    update = energy.CommandExecutionUpdate(request_id="req-1")
    await hub.publish("energy_manager.control_execution", update, "a" * 64)
    assert queue.qsize() == 1

    await hub.revoke_subscriptions()
    assert queue.qsize() == 0
    await hub.publish("energy_manager.control_execution", update, "a" * 64)
    assert queue.qsize() == 0


@pytest.mark.asyncio
async def test_new_subscription_after_revoke_uses_the_new_range() -> None:
    """撤销只针对旧代际；新订阅按新范围正常工作。"""
    hub = _hub()
    stale = _selector(
        hub,
        "energy_manager.device_control",
        energy.DeviceControlWatchFilter(
            scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
            device_ids=["dev-a"],
            include_inputs=True,
            include_output=True,
        ),
    )
    await hub.revoke_subscriptions()

    fresh = _selector(
        hub,
        "energy_manager.device_control",
        energy.DeviceControlWatchFilter(
            scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
            device_ids=["dev-b"],
            include_inputs=True,
            include_output=True,
        ),
    )
    await hub.publish("energy_manager.device_control", _allocation("dev-a", "dev-b"), "a" * 64)
    assert stale.qsize() == 0
    assert fresh.qsize() == 1
    item = fresh.get_nowait()
    payload = energy.EnergyControlObservation()
    assert item.payload.Unpack(payload)
    assert [entry.device_id for entry in payload.allocation.device_states] == ["dev-b"]


@pytest.mark.asyncio
async def test_without_revoke_the_subscription_keeps_working() -> None:
    """未发生授权代际切换时不得错误撤销（Reload 失败 / 仅 Hash 变化）。"""
    hub = _hub()
    queue = _selector(
        hub,
        "energy_manager.device_control",
        energy.DeviceControlWatchFilter(
            scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
            device_ids=["dev-a"],
            include_inputs=True,
            include_output=True,
        ),
    )
    await hub.publish("energy_manager.device_control", _allocation("dev-a"), "a" * 64)
    await hub.publish("energy_manager.device_control", _allocation("dev-a"), "b" * 64)
    assert queue.qsize() == 2
    assert not hub._revoked  # noqa: SLF001


@pytest.mark.asyncio
async def test_revoke_releases_listener_resources_on_stream_end() -> None:
    """流终止后监听器、选择器、损失计数与撤销登记全部释放。"""
    hub = _hub()
    request = _request(
        "energy_manager.device_control",
        energy.DeviceControlWatchFilter(
            scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
            device_ids=["dev-a"],
            include_inputs=True,
            include_output=True,
        ),
    )
    context = _Context()
    stream, first = await _open_stream(hub, request, context, frozenset({"dev-a"}))
    await hub.publish("energy_manager.device_control", _allocation("dev-a"), "a" * 64)
    await asyncio.wait_for(first, timeout=2.0)

    await hub.revoke_subscriptions()
    with pytest.raises(_AbortError):
        await _first_frame(stream)
    await stream.aclose()
    await asyncio.sleep(0.05)

    assert not hub._listeners["energy_manager.device_control"]  # noqa: SLF001
    assert not hub._selectors  # noqa: SLF001
    assert not hub._losses  # noqa: SLF001
    assert not hub._revoked  # noqa: SLF001


@pytest.mark.asyncio
async def test_subscription_registered_after_a_revoke_sweep_is_still_revoked() -> None:
    """注册与撤销扫表的锁排队交错不得让旧授权订阅逃逸。

    Watch 处理器在 `grpc_service` 侧一次性快照旧 `prepared.dto` 授权，随后才在
    `watch_hub` 侧取锁注册。若 `revoke_subscriptions()` 先完成扫表，新队列不在
    `_revoked` 中，却仍携带旧（更宽）授权 —— 失权设备数据会继续流向订阅者。
    """
    hub = _hub()
    request = _request(
        "energy_manager.device_control",
        energy.DeviceControlWatchFilter(
            scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
            device_ids=["dev-a", "dev-b"],
            include_inputs=True,
            include_output=True,
        ),
    )
    context = _Context()

    # 快照旧授权（Reload 前 dev-a、dev-b 均可见），随后让撤销先拿锁扫表。
    stale_allowed = frozenset({"dev-a", "dev-b"})
    stale_epoch = hub.authorization_epoch

    async with hub._lock:  # noqa: SLF001 - 人为制造锁排队以确定性复现交错
        revoke = asyncio.create_task(hub.revoke_subscriptions())
        stream = hub.subscribe(
            request,
            context,  # type: ignore[arg-type]
            allowed_farm="farm-a",
            allowed_devices=stale_allowed,
            authorization_epoch=stale_epoch,
        )
        first = asyncio.create_task(stream.__anext__())
        await asyncio.sleep(0.01)
    await revoke

    # 旧授权快照注册于扫表之后：必须被代际围栏拒绝，而不是收失权设备数据。
    with pytest.raises(_AbortError) as rejected:
        await asyncio.wait_for(first, timeout=1.0)
    assert rejected.value.code == grpc.StatusCode.PERMISSION_DENIED
    assert not context.registered.is_set()
    await stream.aclose()


@pytest.mark.asyncio
async def test_registration_failure_releases_watch_capacity() -> None:
    hub = _hub()
    topic = "energy_manager.device_control"

    class BrokenContext(_Context):
        async def send_initial_metadata(self, metadata: tuple[tuple[str, str], ...]) -> None:
            assert len(hub._listeners[topic]) == 1
            raise ConnectionError("peer closed before headers")

    selected = energy.DeviceControlWatchFilter(scope=energy.SUBSCRIPTION_SCOPE_FARM)
    stream = hub.subscribe(
        _request(topic, selected),
        BrokenContext(),  # type: ignore[arg-type]
        allowed_farm="farm-a",
        allowed_devices=frozenset({"dev-a"}),
        authorization_epoch=hub.authorization_epoch,
    )
    with pytest.raises(ConnectionError, match="peer closed"):
        await _first_frame(stream)
    assert not hub._listeners[topic]
    assert not hub._selectors and not hub._losses and not hub._revoked


@pytest.mark.asyncio
async def test_slow_subscription_reports_exact_gap_then_retained_cycles() -> None:
    hub = WatchHub(runtime_instance_id="bounded", queue_size=2, max_subscribers=1)
    topic = "energy_manager.device_control"
    request = _request(
        topic,
        energy.DeviceControlWatchFilter(
            scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
            device_ids=["dev-a"],
            include_inputs=True,
            include_output=True,
        ),
    )
    stream, first = await _open_stream(hub, request, _Context(), frozenset({"dev-a"}))
    try:
        await hub.publish(topic, _allocation("dev-a"), "a" * 64)
        assert (await asyncio.wait_for(first, timeout=2)).sequence == 1
        async with asyncio.timeout(2):
            for index in range(10):
                payload = _allocation("dev-a")
                payload.allocation.cycle_id = f"cycle-{index}"
                payload.allocation.config_hash = "b" * 64
                payload.allocation.state_revision = index + 1
                output = payload.allocation.allocations[0]
                output.p_set_kw = 100 + index
                output.q_set_kvar = -index
                await hub.publish(topic, payload, "b" * 64)
        gap = await _first_frame(stream)
        assert gap.sequence == 2 and gap.gap.count_known and gap.gap.lost_count == 8
        for seq in (3, 4):
            frame = await _first_frame(stream)
            decoded = energy.EnergyControlObservation()
            assert frame.sequence == seq and frame.config_hash == "b" * 64
            assert frame.data.Unpack(decoded)
            assert decoded.allocation.cycle_id == f"cycle-{seq+5}"
            assert decoded.allocation.config_hash == frame.config_hash
            assert decoded.allocation.state_revision == seq + 6
            assert decoded.allocation.device_states[0].device_id == "dev-a"
            output = decoded.allocation.allocations[0]
            assert output.device_id == "dev-a"
            assert (output.p_set_kw, output.q_set_kvar) == (105 + seq, -seq - 5)
    finally:
        await stream.aclose()
    assert not hub._listeners[topic] and not hub._losses


@pytest.mark.asyncio
async def test_calculation_allocation_and_execution_keep_cycle_identity() -> None:
    hub = WatchHub(runtime_instance_id="cycle", queue_size=4, max_subscribers=2)
    topic = "energy_manager.device_control"
    execution = "energy_manager.control_execution"
    selected = energy.DeviceControlWatchFilter(
        scope=energy.SUBSCRIPTION_SCOPE_FARM,
        include_inputs=True,
        include_intermediate=True,
        include_output=True,
    )
    commands = energy.ControlExecutionWatchFilter(farm_id="farm-a", device_ids=["dev-a"])
    observed, first = await _open_stream(
        hub, _request(topic, selected), _Context(), frozenset({"dev-a"})
    )
    results, receipt = await _open_stream(
        hub, _request(execution, commands), _Context(), frozenset({"dev-a"})
    )
    try:
        digest = "c" * 64
        calculation = energy.EnergyControlObservation()
        calc = calculation.calculation
        calc.cycle_id = "cycle-1"
        calc.config_hash = digest
        calc.state_revision = 12
        calc.channel = energy.CONTROL_CHANNEL_P
        calc.inputs.add(name="p_meas").sample.value.double_value = 80
        calc.intermediate_values.add(name="error").sample.value.double_value = 10
        calc.p_ctrl_kw = 90
        allocation = _allocation("dev-a")
        allocation.allocation.state_revision = 12
        allocation.allocation.config_hash = digest
        allocation.allocation.allocations[0].p_set_kw = 90
        allocation.allocation.allocations[0].q_set_kvar = -5
        update = energy.CommandExecutionUpdate(
            cycle_id="cycle-1", request_id="req-1", dispatch_config_hash=digest
        )
        update.items.add(device_id="dev-a", command_id="cmd-1", outcome="UNKNOWN", io_settled=False)
        await hub.publish(topic, calculation, digest)
        await hub.publish(topic, allocation, digest)
        await hub.publish(execution, update, digest)
        frames = [
            await asyncio.wait_for(first, 2),
            await _first_frame(observed),
            await asyncio.wait_for(receipt, 2),
        ]
        for frame, expected in zip(frames, (calculation, allocation, update), strict=True):
            assert frame.config_hash == digest
            decoded = type(expected)()
            assert frame.data.Unpack(decoded)
            assert decoded == expected
    finally:
        for task in (first, receipt):
            task.cancel()
        await asyncio.gather(first, receipt, return_exceptions=True)
        await observed.aclose()
        await results.aclose()
    assert not any(hub._listeners.values())


@pytest.mark.asyncio
async def test_avc_deadband_allocation_and_settled_execution() -> None:
    """真实 AVC 计算、分配与观察帧，命令结算由受控的查询响应提供。"""
    from dataclasses import replace
    from unittest.mock import Mock

    from contracts import commander_pb2 as cmd
    from energy_manager.application.dto.commander import CommandBinding, TrackedRequest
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
        CycleCoordinator,
    )
    from energy_manager.application.services.fixed_slots import SlotClaim
    from energy_manager.application.use_cases.control_cycle import ChannelCycle
    from energy_manager.application.use_cases.control_input import ControlInputManager
    from energy_manager.domain.services.allocation_planner import AllocationSettings
    from energy_manager.domain.services.control_law import ControllerParameters, Law
    from energy_manager.domain.services.power_allocation import AllocationStrategy
    from energy_manager.domain.value_objects.device import DispatchPolicy, Interval, Sample
    from energy_manager.infrastructure.cycle_runner import EnergyCycleRunner
    from tests.energy_manager.test_p0_regressions import NOW, _definition, _state

    inputs = ControlInputManager(
        (ModeAuthorization(Mode.AVC, True, Source.GRPC, 30, 30),),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes={Mode.AVC: True},
    )
    inputs.accept(ControlInput(Mode.AVC, Source.GRPC, "reactive", -4.9, NOW, NOW + 20), now=NOW)
    option = CalculationConfig(Mode.AVC, Law.DIRECT, ControllerParameters(1.0), epsilon=0.2)
    digest = "e" * 64
    coordinator = CycleCoordinator(
        inputs=inputs,
        calculator=ControlCalculator((option,)),
        active_config=ActiveConfig(digest, NOW),
    )
    base = _state(replace(_definition("dev-a"), dispatch_q=DispatchPolicy.PARTICIPATE))
    device = replace(
        base,
        signals={
            **base.signals,
            "q_meas": Sample(-3.0, NOW, "GOOD", 30),
            "q_enabled": Sample(True, NOW, "GOOD", 30),
            "q_external": Sample(False, NOW, "GOOD", 30),
        },
        owner_q="ENERGY_MANAGER",
        q_bounds=Interval(-10, 10),
    )
    coordinator.publish_states((device,), config_hash=digest)
    snapshot = coordinator.capture("q", SlotClaim(1, 1, 2, 0), now=NOW)
    assert snapshot is not None
    calculation = coordinator.calculate(snapshot, measured={"q_filt": -5.0}, sampled_at_s=NOW)
    allocation = coordinator.allocate(
        snapshot, calculation, settings=AllocationSettings(AllocationStrategy.EQUAL_POWER, 0.01)
    )
    assert allocation.control_cycle_id == calculation.cycle_id
    hub = _hub()
    selected = energy.DeviceControlWatchFilter(
        scope=energy.SUBSCRIPTION_SCOPE_FARM,
        include_inputs=True,
        include_intermediate=True,
        include_output=True,
    )
    topic = "energy_manager.device_control"
    records = _selector(hub, topic, selected)
    redacted = energy.DeviceControlWatchFilter()
    redacted.CopyFrom(selected)
    redacted.include_intermediate = False
    hidden = _selector(hub, topic, redacted)
    results = _selector(
        hub,
        "energy_manager.control_execution",
        energy.ControlExecutionWatchFilter(farm_id="farm-a"),
    )
    engine = Mock()
    engine.config_hash.return_value = digest
    runner = EnergyCycleRunner(
        engine=engine,
        inputs=inputs,
        mode_signals=Mock(),
        watch=hub,
        commander=Mock(),
        commands=(CommandBinding("dev-a", "q", "set-q", "revision", "kvar"),),
        farm_id="farm-a",
        farm_units={"q_meas": "kvar"},
        targets=Mock(),
    )
    cycle = ChannelCycle(
        "q",
        snapshot.selected,
        calculation,
        allocation,
        {"q_filt": Sample(-5.0, NOW, "GOOD", 30)},
        {},
        snapshot.states,
    )
    await runner._publish_channel(cycle, NOW)
    observed = energy.EnergyControlObservation()
    assert records.get_nowait().payload.Unpack(observed)
    calc = observed.calculation
    assert calc.channel == energy.CONTROL_CHANNEL_Q and calc.cycle_id == calculation.cycle_id
    assert calc.config_hash == digest and calc.valid
    assert {v.name: v.sample.value.double_value for v in calc.inputs} == {
        "selected_target": -4.9,
        "q_filt": -5.0,
    }
    assert {v.name: v.sample.value.double_value for v in calc.intermediate_values} == {
        "reference": -4.9,
        "deadband_target": -5.0,
    }
    assert all(v.sample.valid and v.sample.unit == "kvar" for v in calc.intermediate_values)
    assert calc.q_ctrl_kvar == -5.0 and not calc.HasField("p_ctrl_kw")
    filtered = energy.EnergyControlObservation()
    assert hidden.get_nowait().payload.Unpack(filtered)
    assert not filtered.calculation.intermediate_values
    assert filtered.calculation.inputs == calc.inputs
    assert records.get_nowait().payload.Unpack(observed)
    plan = observed.allocation
    assert plan.cycle_id == allocation.cycle_id and plan.config_hash == digest
    assert plan.requested_total == plan.allocated_total == -5.0
    (point,) = plan.allocations
    assert point.device_id == "dev-a" and point.q_set_kvar == -5.0
    tracked = TrackedRequest(
        request_id="req-q",
        cycle_ids=(plan.cycle_id,),
        command_devices=("dev-a",),
        accepted=True,
        progress="APPLIED",
        io_settled=True,
        point_ids=("set-q",),
        command_ids=("cmd-q",),
        dispatch_config_hash=digest,
    )
    response = cmd.GetRequestResultResponse(request_id="req-q", state="SUCCEEDED", io_settled=True)
    response.commands.add(
        command_id="cmd-q",
        device_id="dev-a",
        point_id="set-q",
        state="SUCCEEDED",
        outcome="CONFIRMED_SUCCESS",
        io_settled=True,
    )
    await runner._publish_query(tracked, response)
    update = energy.CommandExecutionUpdate()
    assert results.get_nowait().payload.Unpack(update)
    assert update.cycle_id == plan.cycle_id and update.dispatch_config_hash == digest
    assert update.request_id == "req-q" and update.progress == energy.COMMAND_PROGRESS_APPLIED
    (item,) = update.items
    assert item.device_id == point.device_id and item.channel == energy.CONTROL_CHANNEL_Q
    assert item.io_settled and item.command_id == "cmd-q"
