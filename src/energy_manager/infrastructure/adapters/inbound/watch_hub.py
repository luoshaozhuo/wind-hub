"""Bounded, strongly typed EnergyManager business Watch publication.

Subscribers see already-computed observations; no subscription runs an algorithm.
Each per-subscription queue records overwritten frames as an explicit Gap.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, cast

import grpc
from google.protobuf.any_pb2 import Any as ProtoAny
from google.protobuf.descriptor import Descriptor
from google.protobuf.message import Message

from contracts import common_pb2 as common
from contracts import energy_manager_pb2 as energy


@dataclass(frozen=True, slots=True)
class _Item:
    payload: ProtoAny
    config_hash: str


class WatchHub:
    """Own isolated bounded queues and a single-topic, typed publisher contract."""

    _PAYLOADS: dict[str, type[Message]] = {
        "energy_manager.farm_statistics": energy.FarmStatistics,
        "energy_manager.device_control": energy.EnergyControlObservation,
        "energy_manager.control_execution": energy.CommandExecutionUpdate,
    }
    _FILTERS: dict[str, type[Message]] = {
        "energy_manager.farm_statistics": energy.FarmStatisticsWatchFilter,
        "energy_manager.device_control": energy.DeviceControlWatchFilter,
        "energy_manager.control_execution": energy.ControlExecutionWatchFilter,
    }

    def __init__(self, *, runtime_instance_id: str, queue_size: int, max_subscribers: int):
        if not runtime_instance_id or queue_size <= 0 or max_subscribers <= 0:
            raise ValueError("invalid Watch queue resource limits")
        self._instance = runtime_instance_id
        self._queue_size = queue_size
        self._max = max_subscribers
        self._listeners: dict[str, set[asyncio.Queue[_Item]]] = {
            topic: set() for topic in self._PAYLOADS
        }
        self._lock = asyncio.Lock()
        self._losses: dict[asyncio.Queue[_Item], int] = {}
        # Apply each subscriber's authorized filter before queue admission.
        # Unrelated events must neither evict its data nor count as its loss.
        self._selectors: dict[asyncio.Queue[_Item], tuple[str, Message, str]] = {}
        self._closed = False
        # Reload invalidates old authorization snapshots and queued frames.
        self._revoked: set[asyncio.Queue[_Item]] = set()
        # Bumped by every revoke sweep so a registration that raced the sweep
        # cannot carry a pre-revocation authorization snapshot.
        self._authorization_epoch = 0

    def _validate_filter(self, topic: str, value: ProtoAny) -> Message:
        cls = self._FILTERS[topic]
        if not value.Is(cast(Descriptor, cls.DESCRIPTOR)):
            raise ValueError("Watch requires the declared strongly typed filter")
        selected = cls()
        if not value.Unpack(selected):
            raise ValueError("invalid Watch filter")
        if topic == "energy_manager.device_control":
            assert isinstance(selected, energy.DeviceControlWatchFilter)
            if selected.scope not in (
                energy.SUBSCRIPTION_SCOPE_FARM,
                energy.SUBSCRIPTION_SCOPE_DEVICE,
            ):
                raise ValueError("invalid device subscription scope")
            if selected.scope == energy.SUBSCRIPTION_SCOPE_DEVICE and not selected.device_ids:
                raise ValueError("device subscription requires device IDs")
        if topic == "energy_manager.control_execution":
            assert isinstance(selected, energy.ControlExecutionWatchFilter)
            if not selected.farm_id:
                raise ValueError("control execution Watch requires farm scope")
        return selected

    def has_subscribers(self, topic: str) -> bool:
        return not self._closed and bool(self._listeners[topic])

    async def publish(self, topic: str, message: Message, config_hash: str) -> None:
        expected = self._PAYLOADS.get(topic)
        if expected is None or not isinstance(message, expected) or not config_hash:
            raise ValueError("unregistered or mistyped EnergyManager Watch payload")
        any_value = ProtoAny()
        any_value.Pack(message)
        async with self._lock:
            if self._closed:
                return
            for queue in tuple(self._listeners[topic]):
                if queue in self._revoked:
                    continue
                selected_topic, selected, allowed_farm = self._selectors[queue]
                if selected_topic != topic:
                    continue
                if (
                    topic == "energy_manager.farm_statistics"
                    and isinstance(message, energy.FarmStatistics)
                    and message.farm_id != allowed_farm
                ):
                    continue
                filtered = self._filtered_payload(topic, any_value, selected)
                if filtered is None:
                    continue
                if queue.full():
                    queue.get_nowait()
                    self._losses[queue] += 1
                queue.put_nowait(_Item(filtered, config_hash))

    def _filtered_payload(self, topic: str, source: ProtoAny, selected: Message) -> ProtoAny | None:
        """Apply the authorized business object filter before releasing a frame."""
        payload = self._PAYLOADS[topic]()
        if not source.Unpack(payload):
            raise ValueError("mis-typed business publication")
        if topic == "energy_manager.farm_statistics":
            assert isinstance(selected, energy.FarmStatisticsWatchFilter)
            assert isinstance(payload, energy.FarmStatistics)
            if selected.farm_id and payload.farm_id != selected.farm_id:
                return None
            if selected.fields:
                wanted = set(selected.fields)
                kept = [entry for entry in payload.statistics if entry.name in wanted]
                payload.ClearField("statistics")
                payload.statistics.extend(kept)
        elif topic == "energy_manager.device_control":
            assert isinstance(selected, energy.DeviceControlWatchFilter)
            assert isinstance(payload, energy.EnergyControlObservation)
            if payload.WhichOneof("record") == "calculation":
                if not selected.include_inputs:
                    payload.calculation.ClearField("inputs")
                if not selected.include_intermediate:
                    payload.calculation.ClearField("intermediate_values")
                if not selected.include_output:
                    payload.calculation.ClearField("p_ctrl_kw")
                    payload.calculation.ClearField("q_ctrl_kvar")
            else:
                if not selected.include_inputs:
                    payload.allocation.ClearField("device_states")
                if not selected.include_output:
                    payload.allocation.ClearField("allocations")
                    payload.allocation.ClearField("requested_total")
                    payload.allocation.ClearField("allocated_total")
                    payload.allocation.ClearField("unallocated_total")
            if selected.scope == energy.SUBSCRIPTION_SCOPE_DEVICE:
                allowed = set(selected.device_ids)
                if payload.WhichOneof("record") == "allocation":
                    states = [
                        entry
                        for entry in payload.allocation.device_states
                        if entry.device_id in allowed
                    ]
                    commands = [
                        entry
                        for entry in payload.allocation.allocations
                        if entry.device_id in allowed
                    ]
                    if not states and not commands:
                        return None
                    payload.allocation.ClearField("device_states")
                    payload.allocation.ClearField("allocations")
                    payload.allocation.device_states.extend(states)
                    payload.allocation.allocations.extend(commands)
                # Calculation is a farm common input record, not per-device private values.
            if selected.channel not in (
                energy.CONTROL_CHANNEL_BOTH,
                energy.CONTROL_CHANNEL_UNSPECIFIED,
            ):
                record = (
                    payload.calculation
                    if payload.WhichOneof("record") == "calculation"
                    else payload.allocation
                )
                if record.channel != selected.channel:
                    return None
        elif topic == "energy_manager.control_execution":
            assert isinstance(selected, energy.ControlExecutionWatchFilter)
            assert isinstance(payload, energy.CommandExecutionUpdate)
            if selected.request_ids and payload.request_id not in set(selected.request_ids):
                return None
            if selected.device_ids or selected.channel not in (
                energy.CONTROL_CHANNEL_BOTH,
                energy.CONTROL_CHANNEL_UNSPECIFIED,
            ):
                allow = set(selected.device_ids)
                items = [
                    entry
                    for entry in payload.items
                    if (not allow or entry.device_id in allow)
                    and (
                        selected.channel
                        in (
                            energy.CONTROL_CHANNEL_BOTH,
                            energy.CONTROL_CHANNEL_UNSPECIFIED,
                        )
                        or entry.channel == selected.channel
                    )
                ]
                if not items:
                    return None
                payload.ClearField("items")
                payload.items.extend(items)
        result = ProtoAny()
        result.Pack(payload)
        return result

    @property
    def authorization_epoch(self) -> int:
        """Generation of the active authorization snapshot."""
        return self._authorization_epoch

    async def subscribe(
        self,
        request: common.WatchRequest,
        context: grpc.aio.ServicerContext[Any, Any],
        *,
        allowed_farm: str,
        allowed_devices: frozenset[str],
        authorization_epoch: int,
    ) -> AsyncIterator[common.WatchFrame]:
        topic = request.topic
        if topic not in self._PAYLOADS or request.min_emit_interval_ms > 60_000:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid business Watch topic")
        try:
            selected = self._validate_filter(topic, request.filter)
            farm = getattr(selected, "farm_id", "")
            if farm and farm != allowed_farm:
                await context.abort(grpc.StatusCode.PERMISSION_DENIED, "unauthorized farm")
            devices = frozenset(getattr(selected, "device_ids", ()))
            if not devices.issubset(allowed_devices):
                await context.abort(grpc.StatusCode.PERMISSION_DENIED, "unauthorized device scope")
        except ValueError as exc:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
        queue: asyncio.Queue[_Item] = asyncio.Queue(maxsize=self._queue_size)
        async with self._lock:
            if self._closed or sum(map(len, self._listeners.values())) >= self._max:
                await context.abort(
                    grpc.StatusCode.RESOURCE_EXHAUSTED, "Watch capacity unavailable"
                )
            # The caller's authorization was snapshotted before this lock. A
            # revoke sweep that already ran would have missed this queue, so
            # refuse rather than register a stale generation.
            if authorization_epoch != self._authorization_epoch:
                await context.abort(
                    grpc.StatusCode.PERMISSION_DENIED,
                    "Watch authorization expired before subscription registration",
                )
            self._listeners[topic].add(queue)
            self._losses[queue] = 0
            self._selectors[queue] = (topic, selected, allowed_farm)
        sequence = 0
        last_emit = 0.0
        min_interval = request.min_emit_interval_ms / 1000
        try:
            # 先登记再确认订阅，首个业务事件可能依赖客户端后续的控制请求。
            await context.send_initial_metadata((("watch-ready", "1"),))
            while not context.done():
                if queue in self._revoked:
                    await context.abort(
                        grpc.StatusCode.PERMISSION_DENIED,
                        "Watch authorization expired after configuration reload",
                    )
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=0.5)
                except TimeoutError:
                    if self._closed:
                        return
                    continue
                # A frame queued before Reload must never escape after
                # its authorization generation has been revoked.
                if queue in self._revoked:
                    await context.abort(
                        grpc.StatusCode.PERMISSION_DENIED,
                        "Watch authorization expired after configuration reload",
                    )
                # No frames are emitted from the original queue when access is gone;
                # the host interceptor independently rechecks each streamed frame.
                missed = self._losses[queue]
                if missed:
                    self._losses[queue] = 0
                    sequence += 1
                    gap = common.WatchFrame(
                        topic=topic,
                        runtime_instance_id=self._instance,
                        sequence=sequence,
                        config_hash=item.config_hash,
                        gap=common.WatchGap(
                            lost_count=missed,
                            count_known=True,
                            reason="bounded_subscription_overflow",
                        ),
                    )
                    gap.emitted_at.GetCurrentTime()
                    if queue in self._revoked:
                        await context.abort(
                            grpc.StatusCode.PERMISSION_DENIED,
                            "Watch authorization expired after configuration reload",
                        )
                    yield gap
                if queue in self._revoked:
                    await context.abort(
                        grpc.StatusCode.PERMISSION_DENIED,
                        "Watch authorization expired after configuration reload",
                    )
                now = asyncio.get_running_loop().time()
                if min_interval and now - last_emit < min_interval:
                    self._losses[queue] += 1
                    continue
                filtered = self._filtered_payload(topic, item.payload, selected)
                if filtered is None:
                    continue
                sequence += 1
                frame = common.WatchFrame(
                    topic=topic,
                    runtime_instance_id=self._instance,
                    sequence=sequence,
                    config_hash=item.config_hash,
                    data=filtered,
                )
                frame.emitted_at.GetCurrentTime()
                yield frame
                last_emit = now
        finally:
            async with self._lock:
                self._listeners[topic].discard(queue)
                self._losses.pop(queue, None)
                self._selectors.pop(queue, None)
                self._revoked.discard(queue)

    async def revoke_subscriptions(self) -> None:
        """Fail closed on a changed runtime authorization generation.

        The next stream iteration aborts PERMISSION_DENIED instead of
        draining frames buffered under a previous device/Farm policy.
        """
        async with self._lock:
            self._authorization_epoch += 1
            for listeners in self._listeners.values():
                for queue in listeners:
                    self._revoked.add(queue)
                    while not queue.empty():
                        queue.get_nowait()

    async def close(self) -> None:
        async with self._lock:
            self._closed = True
