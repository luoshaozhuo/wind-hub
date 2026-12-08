"""Per-worker bounded write ownership, independent of transport adapters."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from typing import TypeVar

T = TypeVar("T")


class OutputQuota:
    """One global, per-Sink and physical-endpoint admission gate.

    Native operations retain all permits until the native Task actually
    settles, even when the caller is cancelled. Capacity shrink never cancels
    an already admitted operation.
    """

    def __init__(
        self,
        *,
        global_capacity: int,
        sink_capacities: Mapping[str, int],
        endpoints: Mapping[str, str],
    ) -> None:
        self._condition = asyncio.Condition()
        self._global_limit = self._valid(global_capacity)
        self._sink_limits = {key: self._valid(value) for key, value in sink_capacities.items()}
        self._endpoints = dict(endpoints)
        if set(self._sink_limits) != set(self._endpoints):
            raise ValueError("physical output quota targets are incomplete")
        self._physical_limits = self._minimum_endpoints()
        self._global_active = 0
        self._sink_active = {key: 0 for key in self._sink_limits}
        self._physical_active = {key: 0 for key in self._physical_limits}

    @staticmethod
    def _valid(value: int) -> int:
        if type(value) is not int or not 1 <= value <= 1024:
            raise ValueError("Sink in-flight quota must be within 1..1024")
        return value

    def _minimum_endpoints(self) -> dict[str, int]:
        limits: dict[str, int] = {}
        for sink_id, endpoint in self._endpoints.items():
            limits[endpoint] = min(limits.get(endpoint, 1024), self._sink_limits[sink_id])
        return limits

    async def update(
        self, *, global_capacity: int, sink_capacities: Mapping[str, int]
    ) -> None:
        """New admission sees shrunk limits; old native Tasks retain permits."""
        if set(sink_capacities) != set(self._endpoints):
            raise ValueError("cannot silently alter physical endpoint ownership")
        async with self._condition:
            self._global_limit = self._valid(global_capacity)
            self._sink_limits = {
                key: self._valid(value) for key, value in sink_capacities.items()
            }
            self._physical_limits = self._minimum_endpoints()
            self._condition.notify_all()

    async def _acquire(self, sink_id: str) -> None:
        if sink_id not in self._sink_limits:
            raise ValueError("unknown output Sink quota identity")
        endpoint = self._endpoints[sink_id]
        async with self._condition:
            await self._condition.wait_for(
                lambda: (
                    self._global_active < self._global_limit
                    and self._sink_active[sink_id] < self._sink_limits[sink_id]
                    and self._physical_active[endpoint] < self._physical_limits[endpoint]
                )
            )
            self._global_active += 1
            self._sink_active[sink_id] += 1
            self._physical_active[endpoint] += 1

    async def _release(self, sink_id: str) -> None:
        endpoint = self._endpoints[sink_id]
        async with self._condition:
            self._global_active -= 1
            self._sink_active[sink_id] -= 1
            self._physical_active[endpoint] -= 1
            self._condition.notify_all()

    async def run(
        self, sink_id: str, operation: Callable[[], Awaitable[T]]
    ) -> T:
        await self._acquire(sink_id)
        try:
            native = asyncio.create_task(operation())
        except BaseException:
            await self._release(sink_id)
            raise

        def settle(_completed: asyncio.Task[T]) -> None:
            # A caller's CancelledError is not a native negative ACK.
            asyncio.create_task(self._release(sink_id))

        native.add_done_callback(settle)
        return await asyncio.shield(native)

    @property
    def in_flight(self) -> int:
        return self._global_active
