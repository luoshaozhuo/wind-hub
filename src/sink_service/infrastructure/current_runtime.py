"""One Sink process owning typed Realtime and Reliable Deliveries.

Live target ownership, subscription, Kafka ACK and DLQ state remain in the
two runtime implementations, never in a YAML generation or a compatibility
IPC worker. Stop is synchronous and cannot discard unsettled target I/O.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from core.configuration.semantic_archive import SemanticBindingArchive
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.application.runtime_config import RuntimeSinkPlan, sink_plan
from sink_service.infrastructure.current_realtime import CurrentSinkRealtime
from sink_service.infrastructure.current_reliable import CurrentReliableDeliveryRuntime


class CurrentSinkRuntime:
    """Compose exactly one physical output owner per active Delivery."""

    def __init__(self, source: CurrentRuntimeConfig) -> None:
        self.source = source
        self.plan: RuntimeSinkPlan = sink_plan(source)
        dto = source.config.sink
        self.realtime = CurrentSinkRealtime(source)
        self.archive = SemanticBindingArchive(Path("/app/data/sink/semantics"))
        devices = {device.device_id: device for device in dto.devices}
        tables = {table.table_name: table for table in dto.point_tables}
        targets = {target.id: target for target in dto.targets}
        for device in devices.values():
            table = tables.get(device.point_table_name)
            if table is None:
                raise ValueError("Sink source Device has no PointTable")
            self.archive.pin(device, table)
        self.reliable: dict[str, CurrentReliableDeliveryRuntime] = {}
        for item in self.plan.deliveries:
            if not item.enabled or item.mode != "reliable":
                continue
            target = targets.get(item.sink_id)
            if target is None:
                raise ValueError("Reliable Delivery target does not exist")
            points: dict[str, frozenset[str]] = {}
            for device in devices.values():
                if device.group != item.device_group or not device.enabled:
                    continue
                table = tables.get(device.point_table_name)
                if table is None:
                    raise ValueError("Reliable Device lacks a PointTable")
                selected = frozenset(
                    point.point_name for point in table.points
                    if item.point_group in point.point_groups
                )
                if not selected:
                    raise ValueError("Reliable Delivery device has an empty PointGroup")
                points[device.device_id] = selected
            if not points:
                raise ValueError("Reliable Delivery has no eligible Device")
            self.reliable[item.delivery_id] = CurrentReliableDeliveryRuntime(
                source=self.plan,
                delivery=item,
                target=target,
                points_by_device=points,
                archive=self.archive,
            )
        self._started = False
        self._closed = False
        self._operations = asyncio.Lock()
        self._stopped_tasks: set[str] = set()

    async def start(self) -> None:
        if self._started or self._closed:
            raise RuntimeError("Sink runtime cannot start twice")
        launched: list[CurrentReliableDeliveryRuntime] = []
        realtime_ready = False
        try:
            await self.realtime.start()
            realtime_ready = True
            for runtime in self.reliable.values():
                await runtime.start()
                launched.append(runtime)
            self._started = True
        except BaseException:
            for runtime in reversed(launched):
                await asyncio.shield(runtime.stop())
            if realtime_ready:
                await asyncio.shield(self.realtime.stop())
            raise

    async def stop(self) -> None:
        if self._closed:
            return
        self._closed = True
        errors: list[Exception] = []
        for runtime in reversed(tuple(self.reliable.values())):
            try:
                await asyncio.shield(runtime.stop())
            except Exception as exc:
                errors.append(exc)
        try:
            await asyncio.shield(self.realtime.stop())
        except Exception as exc:
            errors.append(exc)
        if errors:
            raise ExceptionGroup("Sink could not confirm target I/O shutdown", errors)

    async def set_delivery(self, delivery_id: str, *, start: bool) -> str:
        """Apply an explicit business Task transition; never update Configuration."""
        async with self._operations:
            if not self._started or self._closed:
                raise RuntimeError("Sink Service is not ready")
            task = next(
                (item for item in self.plan.deliveries if item.delivery_id == delivery_id),
                None,
            )
            if task is None:
                raise LookupError("Delivery does not exist")
            if not task.enabled:
                raise ValueError("Delivery is disabled in Configuration")
            if task.mode == "realtime":
                if start:
                    await self.realtime.start_delivery(delivery_id)
                    self._stopped_tasks.discard(delivery_id)
                else:
                    await self.realtime.stop_delivery(delivery_id)
                    self._stopped_tasks.add(delivery_id)
            else:
                runtime = self.reliable[delivery_id]
                if start and delivery_id in self._stopped_tasks:
                    await runtime.start()
                    self._stopped_tasks.remove(delivery_id)
                elif not start and delivery_id not in self._stopped_tasks:
                    await asyncio.shield(runtime.stop())
                    self._stopped_tasks.add(delivery_id)
            return self.actual_state(delivery_id)

    def actual_state(self, delivery_id: str) -> str:
        if self._closed or not self._started:
            return "STOPPED"
        if delivery_id in self._stopped_tasks:
            return "STOPPED"
        runtime = self.reliable.get(delivery_id)
        if runtime is not None:
            task = runtime._task
            if task is None or task.done():
                return "FAILED"
            return "RUNNING" if not runtime.last_error else "DEGRADED"
        if delivery_id in self.realtime.status.delivery_ids:
            return (
                "RUNNING" if self.realtime.status.source_connected
                else "DEGRADED"
            )
        return "STOPPED"

    def last_error(self, delivery_id: str) -> str:
        runtime = self.reliable.get(delivery_id)
        if runtime is not None:
            return runtime.last_error
        return self.realtime._ingress.last_error if (
            delivery_id in self.realtime.status.delivery_ids
        ) else ""
