"""Per-worker bounded write ownership, independent of transport adapters."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Mapping
from contextlib import asynccontextmanager
from typing import Any, TypeVar

from sink_service.domain.value_objects.outcome import BatchOutcome

T = TypeVar("T")


class SubmissionWindow:
    """只约束原生调用前的等待。冻结能唤醒冻结前已进入的等待者。"""

    def __init__(self) -> None:
        self._deadline: float | None = None
        self._waiting: set[asyncio.Timeout] = set()

    @property
    def frozen(self) -> bool:
        return self._deadline is not None and time.monotonic() >= self._deadline

    def freeze(self, deadline: float) -> None:
        if self._deadline is not None and deadline >= self._deadline:
            return
        self._deadline = deadline
        if not self._waiting:
            return
        at = asyncio.get_running_loop().time() + (deadline - time.monotonic())
        for waiter in self._waiting:
            if not waiter.expired():
                waiter.reschedule(at)

    @asynccontextmanager
    async def before_submit(self) -> AsyncIterator[None]:
        remaining = None if self._deadline is None else self._deadline - time.monotonic()
        if remaining is not None and remaining <= 0:
            raise TimeoutError("submission frozen")
        async with asyncio.timeout(remaining) as timer:
            self._waiting.add(timer)
            try:
                yield
            finally:
                self._waiting.discard(timer)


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
        self._windows = {key: SubmissionWindow() for key in sink_capacities}
        self._condition = asyncio.Condition()
        self._global_limit = self._valid(global_capacity)
        self._sink_limits = {key: self._valid(value) for key, value in sink_capacities.items()}
        self._endpoints = dict(endpoints)
        if set(self._sink_limits) != set(self._endpoints):
            raise ValueError("physical output quota targets are incomplete")
        self._physical_limits = self._minimum_endpoints()
        self._global_active = 0
        self._sink_active = dict.fromkeys(self._sink_limits, 0)
        self._physical_active = dict.fromkeys(self._physical_limits, 0)
        # A cancelled native operation has UNKNOWN external effects. Quarantine
        # the whole endpoint, not merely the Sink ID that submitted it.
        self._quarantined_endpoints: set[str] = set()
        self._recovering = dict.fromkeys(self._physical_limits, 0)
        self._release_tasks: set[asyncio.Task[None]] = set()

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

    def freeze_submissions(self, sink_id: str, deadline: float) -> None:
        if sink_id not in self._sink_limits:
            raise ValueError("unknown output Sink quota identity")
        self._windows[sink_id].freeze(deadline)

    async def _acquire(self, sink_id: str) -> None:
        if sink_id not in self._sink_limits:
            raise ValueError("unknown output Sink quota identity")
        endpoint = self._endpoints[sink_id]
        async with self._condition:
            await self._condition.wait_for(
                lambda: (
                    endpoint in self._quarantined_endpoints
                    or (
                        not self._recovering[endpoint]
                        and self._global_active < self._global_limit
                        and self._sink_active[sink_id] < self._sink_limits[sink_id]
                        and self._physical_active[endpoint] < self._physical_limits[endpoint]
                    )
                )
            )
            if endpoint in self._quarantined_endpoints:
                raise RuntimeError("physical Sink endpoint has UNKNOWN native I/O")
            self._global_active += 1
            self._sink_active[sink_id] += 1
            self._physical_active[endpoint] += 1

    async def _notify_quarantine(self) -> None:
        async with self._condition:
            self._condition.notify_all()

    async def _release(self, sink_id: str) -> None:
        endpoint = self._endpoints[sink_id]
        async with self._condition:
            self._global_active -= 1
            self._sink_active[sink_id] -= 1
            self._physical_active[endpoint] -= 1
            self._condition.notify_all()

    async def run_resident(
        self,
        sink_id: str,
        operation: Callable[[], Coroutine[Any, Any, BatchOutcome]],
        fence_unknown: Callable[[], Awaitable[None]] | None,
    ) -> BatchOutcome:
        """仅由独立常驻写入器调用，调用方的取消不传播到此处。"""
        window = self._windows[sink_id]
        async with window.before_submit():
            await self._acquire(sink_id)
        endpoint = self._endpoints[sink_id]
        try:
            if window.frozen:
                result = BatchOutcome((), (), "TARGET_NOT_SUBMITTED")
            else:
                result = await operation()
            if result.native_unknown:
                if fence_unknown is None:
                    self._quarantined_endpoints.add(endpoint)
                    await self._notify_quarantine()
                    return result
                self._recovering[endpoint] += 1
                try:
                    await fence_unknown()
                finally:
                    self._recovering[endpoint] -= 1
            await self._release(sink_id)
            return result
        except BaseException:
            # 未知外部效果必须保留配额，直至权威隔离。
            self._quarantined_endpoints.add(endpoint)
            await self._notify_quarantine()
            raise

    async def run(
        self,
        sink_id: str,
        operation: Callable[[], Coroutine[Any, Any, T]],
        *,
        fence_unknown: Callable[[], Awaitable[None]] | None = None,
        on_frozen: Callable[[], T] | None = None,
    ) -> T:
        if on_frozen is None:
            await self._acquire(sink_id)
        else:
            window = self._windows.get(sink_id)
            if window is None:
                raise ValueError("unknown output Sink quota identity")
            try:
                async with window.before_submit():
                    await self._acquire(sink_id)
            except TimeoutError:
                return on_frozen()

        endpoint = self._endpoints[sink_id]
        fenced = False

        async def guarded_operation() -> T:
            nonlocal fenced
            # An endpoint may become unsafe while this Task was queued for
            # scheduling after admission. Never enter native I/O in that case.
            if self._endpoints[sink_id] in self._quarantined_endpoints:
                raise RuntimeError("physical Sink endpoint quarantined before native I/O")
            outcome = await operation()
            if isinstance(outcome, BatchOutcome) and outcome.native_unknown and fence_unknown:
                # 已准入操作可能并发结束，每个写入器都须独立完成服务端隔离。
                self._recovering[endpoint] += 1
                try:
                    await fence_unknown()
                    fenced = True
                except BaseException:
                    self._quarantined_endpoints.add(endpoint)
                    raise
                finally:
                    self._recovering[endpoint] -= 1
            return outcome

        try:
            native: asyncio.Task[T] = asyncio.create_task(guarded_operation())
        except BaseException:
            await self._release(sink_id)
            raise

        def settle(completed: asyncio.Task[T]) -> None:
            # A raised native exception is not proof of a rejected write:
            # timeout, disconnect and adapter errors may follow a remote commit.
            # Neither cancellation nor exceptional completion may release the
            # endpoint permit or allow another write until authoritative fencing.
            if completed.cancelled() or completed.exception() is not None:
                self._quarantined_endpoints.add(self._endpoints[sink_id])
                asyncio.create_task(self._notify_quarantine())
                return
            outcome = completed.result()
            if isinstance(outcome, BatchOutcome) and outcome.native_unknown and not fenced:
                self._quarantined_endpoints.add(self._endpoints[sink_id])
                asyncio.create_task(self._notify_quarantine())
                return
            release = asyncio.create_task(self._release(sink_id))
            self._release_tasks.add(release)
            release.add_done_callback(self._release_tasks.discard)

        native.add_done_callback(settle)
        return await asyncio.shield(native)

    async def require_safe_shutdown(self) -> None:
        """Wait for accounted terminal callbacks before certifying release."""
        while self._release_tasks:
            # 已完成的任务可能同步返回，不能依赖下一轮事件循环才执行的清理回调。
            pending = tuple(self._release_tasks)
            await asyncio.gather(*(asyncio.shield(task) for task in pending))
            self._release_tasks.difference_update(pending)
        if self._quarantined_endpoints:
            raise RuntimeError("physical Sink I/O remains quarantined and unsettled")
        if self._global_active:
            raise RuntimeError("physical Sink permits remain in flight")

    def quarantined_for_sink(self, sink_id: str) -> bool:
        """仅隔离终态未知的物理端点，正常在途不阻断共享投递。"""
        return self._endpoints[sink_id] in self._quarantined_endpoints

    def unsettled_for_sink(self, sink_id: str) -> bool:
        """Report native ownership shared by all Sink IDs at one endpoint."""
        endpoint = self._endpoints.get(sink_id)
        return endpoint is not None and (
            endpoint in self._quarantined_endpoints or self._physical_active[endpoint] > 0
        )

    @property
    def quarantined_endpoints(self) -> frozenset[str]:
        return frozenset(self._quarantined_endpoints)

    @property
    def in_flight(self) -> int:
        return self._global_active
