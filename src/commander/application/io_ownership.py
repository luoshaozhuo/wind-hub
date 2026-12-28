"""单一许可所有者与设备会话回收。迟到任务只有在核实隔离后才交还许可。"""

import asyncio
import time
from collections import defaultdict
from collections.abc import Callable

from commander.application.device_queue import QueueEntry
from commander.application.ports.write import SessionFactory, SettlementSession, WriteSession


class Permits:
    def __init__(self, capacity: int) -> None:
        self._gate = asyncio.BoundedSemaphore(capacity)
        self.retained: dict[str, int] = defaultdict(int)

    def release(self) -> None:
        self._gate.release()

    async def acquire(self, entry: QueueEntry) -> bool:
        if entry.terminal_in_queue or entry.deadline <= time.monotonic():
            return False
        # 无排队者且有空位时，Semaphore.acquire 直接返回，不另建竞争任务。
        if not self._gate.locked():
            await self._gate.acquire()
            if entry.terminal_in_queue or entry.deadline <= time.monotonic():
                self._gate.release()
                return False
            return True
        entry.wakeup = asyncio.Event()
        acquire = asyncio.create_task(self._gate.acquire())
        wakeup = asyncio.create_task(entry.wakeup.wait())
        interrupted = False
        try:
            await asyncio.wait(
                {acquire, wakeup},
                timeout=max(entry.deadline - time.monotonic(), 0.0),
                return_when=asyncio.FIRST_COMPLETED,
            )
        except asyncio.CancelledError:
            interrupted = True
        finally:
            wakeup.cancel()
            await asyncio.gather(wakeup, return_exceptions=True)
            if not acquire.done():
                acquire.cancel()
                await asyncio.gather(acquire, return_exceptions=True)
        acquired = (
            acquire.done()
            and not acquire.cancelled()
            and acquire.exception() is None
            and acquire.result()
        )
        if interrupted:
            if acquired:
                self._gate.release()
            raise asyncio.CancelledError
        if not acquired or entry.terminal_in_queue or entry.deadline <= time.monotonic():
            if acquired:
                self._gate.release()
            return False
        return True

    def retain(self, device_id: str) -> None:
        """Transfer the current permit into retained ownership until isolation."""
        self.retained[device_id] += 1

    def release_retained(self, device_id: str) -> None:
        for _ in range(self.retained.pop(device_id, 0)):
            self._gate.release()


class Sessions:
    def __init__(self, factory: SessionFactory, idle_timeout: float) -> None:
        self.factory = factory
        self._idle_timeout = idle_timeout
        self.active: dict[str, WriteSession] = {}
        self.closing: dict[str, asyncio.Task[None]] = {}
        self.idle_closing: set[str] = set()

    def close_task(self, device_id: str, session: WriteSession) -> asyncio.Task[None]:
        if device_id not in self.closing:
            self.closing[device_id] = asyncio.create_task(session.close())
        return self.closing[device_id]

    def open_for(self, device_id: str) -> WriteSession:
        if device_id not in self.active:
            self.active[device_id] = self.factory(device_id)
        return self.active[device_id]

    async def expire(self, device_id: str, busy: Callable[[], bool], blocked: set[str]) -> None:
        await asyncio.sleep(self._idle_timeout)
        if busy() or device_id in blocked:
            return
        session = self.active.get(device_id)
        if session is None:
            return
        self.idle_closing.add(device_id)
        try:
            await session.close()
            self.active.pop(device_id, None)
        except BaseException:
            blocked.add(device_id)
        finally:
            self.idle_closing.discard(device_id)


async def confirm_remote(factory: SessionFactory, device_id: str, pending: tuple[str, ...]) -> bool:
    probe = factory(device_id)
    if not isinstance(probe, SettlementSession):
        return False
    try:
        await probe.connect()
        for command_id in pending:
            if not await probe.write_settled(command_id):
                return False
    finally:
        await probe.close()
    return True
