"""EnergyManager WatchHub 订阅隔离（业务 Topic 过滤与授权边界）。

覆盖本轮 WatchHub 整改的关键不变量：过滤发生在有界队列准入之前、非匹配设备
不占槽不逐出、无匹配 Allocation 不发空业务帧、FARM 不跨场泄露、非法请求显式
拒绝。全部用真实 WatchHub 实现，不 mock 被测类。
"""

from __future__ import annotations

import asyncio
from typing import Any

import grpc
import pytest

from contracts import energy_manager_pb2 as energy
from energy_manager.infrastructure.adapters.inbound.watch_hub import WatchHub

pytestmark = [pytest.mark.module, pytest.mark.functional]


class _AbortError(Exception):
    def __init__(self, code: grpc.StatusCode, details: str) -> None:
        super().__init__(details)
        self.code = code
        self.details = details


class _Context:
    async def abort(self, code: grpc.StatusCode, details: str) -> None:
        raise _AbortError(code, details)


def _device_filter(**kwargs: Any) -> bytes:
    return energy.DeviceControlWatchFilter(**kwargs).SerializeToString()


def _allocation_observation(*device_ids: str) -> energy.EnergyControlObservation:
    observation = energy.EnergyControlObservation()
    record = observation.allocation
    record.cycle_id = "cycle-1"
    record.channel = energy.CONTROL_CHANNEL_P
    for device_id in device_ids:
        record.device_states.add(device_id=device_id)
        record.allocations.add(device_id=device_id, p_set_kw=1.0)
    record.requested_total = float(len(device_ids))
    record.allocated_total = float(len(device_ids))
    return observation


def _hub() -> WatchHub:
    return WatchHub(runtime_instance_id="rt-1", queue_size=4, max_subscribers=8)


def _request(topic: str, filter_message: Any) -> Any:
    from google.protobuf.any_pb2 import Any as ProtoAny

    from contracts import common_pb2 as common

    packed = ProtoAny()
    packed.Pack(filter_message)
    return common.WatchRequest(topic=topic, filter=packed)


def _selector(
    hub: WatchHub, topic: str, selected: Any, queue_maxsize: int = 4
) -> asyncio.Queue[Any]:
    """Install one subscription selector directly for isolation checks."""
    queue: asyncio.Queue[Any] = asyncio.Queue(maxsize=queue_maxsize)
    hub._listeners[topic].add(queue)  # noqa: SLF001
    hub._losses[queue] = 0  # noqa: SLF001
    hub._selectors[queue] = (topic, selected, "farm-a")  # noqa: SLF001
    return queue


@pytest.mark.asyncio
async def test_device_subscription_keeps_only_authorized_devices() -> None:
    """未授权设备的数据不得进入订阅者队列。"""
    hub = _hub()
    selected = energy.DeviceControlWatchFilter(
        scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
        device_ids=["dev-a"],
        include_inputs=True,
        include_output=True,
    )
    queue = _selector(hub, "energy_manager.device_control", selected)

    await hub.publish(
        "energy_manager.device_control",
        _allocation_observation("dev-a", "dev-b"),
        "a" * 64,
    )

    assert queue.qsize() == 1
    item = queue.get_nowait()
    payload = energy.EnergyControlObservation()
    assert item.payload.Unpack(payload)
    assert [entry.device_id for entry in payload.allocation.device_states] == ["dev-a"]
    assert [entry.device_id for entry in payload.allocation.allocations] == ["dev-a"]


@pytest.mark.asyncio
async def test_nonmatching_device_never_consumes_a_queue_slot() -> None:
    """不匹配设备不占用订阅队列，也不挤出合法数据。"""
    hub = _hub()
    selected = energy.DeviceControlWatchFilter(
        scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
        device_ids=["dev-a"],
        include_inputs=True,
        include_output=True,
    )
    queue = _selector(hub, "energy_manager.device_control", selected, queue_maxsize=1)

    await hub.publish("energy_manager.device_control", _allocation_observation("dev-a"), "a" * 64)
    await hub.publish("energy_manager.device_control", _allocation_observation("dev-b"), "a" * 64)
    await hub.publish("energy_manager.device_control", _allocation_observation("dev-c"), "a" * 64)

    assert queue.qsize() == 1
    assert hub._losses[queue] == 0  # noqa: SLF001
    item = queue.get_nowait()
    payload = energy.EnergyControlObservation()
    assert item.payload.Unpack(payload)
    assert [entry.device_id for entry in payload.allocation.device_states] == ["dev-a"]


@pytest.mark.asyncio
async def test_allocation_without_matching_device_emits_no_frame() -> None:
    """完全无匹配设备的 Allocation 记录不应产生空业务帧。"""
    hub = _hub()
    selected = energy.DeviceControlWatchFilter(
        scope=energy.SUBSCRIPTION_SCOPE_DEVICE,
        device_ids=["dev-a"],
        include_inputs=True,
        include_output=True,
    )
    queue = _selector(hub, "energy_manager.device_control", selected)

    await hub.publish("energy_manager.device_control", _allocation_observation("dev-z"), "a" * 64)
    assert queue.qsize() == 0


@pytest.mark.asyncio
async def test_farm_statistics_never_crosses_farms() -> None:
    """FARM 订阅不能跨 Farm 泄露。"""
    hub = _hub()
    selected = energy.FarmStatisticsWatchFilter(farm_id="farm-a")
    queue = _selector(hub, "energy_manager.farm_statistics", selected)

    foreign = energy.FarmStatistics(farm_id="farm-b")
    foreign.statistics.add(name="p_total_kw")
    await hub.publish("energy_manager.farm_statistics", foreign, "a" * 64)
    assert queue.qsize() == 0

    mine = energy.FarmStatistics(farm_id="farm-a")
    mine.statistics.add(name="p_total_kw")
    await hub.publish("energy_manager.farm_statistics", mine, "a" * 64)
    assert queue.qsize() == 1


@pytest.mark.asyncio
async def test_illegal_topic_filter_and_scope_are_rejected() -> None:
    """不合法 Filter、设备 ID、Topic 必须明确拒绝。"""
    hub = _hub()
    context = _Context()

    async def _first(request: Any) -> Any:
        stream = hub.subscribe(
            request,
            context,
            allowed_farm="farm-a",
            allowed_devices=frozenset({"dev-a"}),
            authorization_epoch=hub.authorization_epoch,
        )
        return await stream.__anext__()

    with pytest.raises(_AbortError) as unknown_topic:
        await _first(_request("no.such.topic", energy.DeviceControlWatchFilter()))
    assert unknown_topic.value.code == grpc.StatusCode.INVALID_ARGUMENT

    with pytest.raises(_AbortError) as unauthorized_device:
        await _first(
            _request(
                "energy_manager.device_control",
                energy.DeviceControlWatchFilter(
                    scope=energy.SUBSCRIPTION_SCOPE_DEVICE, device_ids=["dev-foreign"]
                ),
            )
        )
    assert unauthorized_device.value.code == grpc.StatusCode.PERMISSION_DENIED

    with pytest.raises(_AbortError) as unauthorized_farm:
        await _first(
            _request(
                "energy_manager.farm_statistics",
                energy.FarmStatisticsWatchFilter(farm_id="farm-foreign"),
            )
        )
    assert unauthorized_farm.value.code == grpc.StatusCode.PERMISSION_DENIED
