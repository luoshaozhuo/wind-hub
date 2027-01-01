"""单一许可所有者与设备会话回收。迟到任务只有在核实隔离后才交还许可。"""

import asyncio
import time
from collections import OrderedDict, defaultdict
from collections.abc import Callable

from commander.application.device_queue import QueueEntry
from commander.application.ports.write import SessionFactory, SettlementSession, WriteSession


class Permits:
    def __init__(self, capacity: int) -> None:
        if capacity < 0:
            raise ValueError("许可容量不能为负数")
        self._available = self._capacity = capacity
        self._waiting: OrderedDict[asyncio.Event, None] = OrderedDict()
        self._granted: set[asyncio.Event] = set()
        self.retained: dict[str, int] = defaultdict(int)

    def release(self) -> None:
        """直接向队首交接一次，终止请求不接收许可。"""
        while self._waiting:
            event, _ = self._waiting.popitem(last=False)
            if not event.is_set():
                self._granted.add(event)
                event.set()
                return
        if self._available >= self._capacity:
            raise ValueError("重复归还执行许可")
        self._available += 1

    async def acquire(self, entry: QueueEntry) -> bool:
        if entry.terminal_in_queue or entry.deadline <= time.monotonic():
            return False
        if self._available:
            self._available -= 1
            return True
        event = asyncio.Event()
        entry.wakeup = event
        self._waiting[event] = None
        taken = False
        try:
            async with asyncio.timeout(max(0.0, entry.deadline - time.monotonic())):
                await event.wait()
            taken = (
                event in self._granted
                and not entry.terminal_in_queue
                and entry.deadline > time.monotonic()
            )
            return taken
        except TimeoutError:
            return False
        finally:
            entry.wakeup = None
            if event in self._waiting:
                del self._waiting[event]
            if event in self._granted:
                self._granted.remove(event)
                if not taken:
                    self.release()

    def retain(self, device_id: str) -> None:
        """Transfer the current permit into retained ownership until isolation."""
        self.retained[device_id] += 1

    def release_retained(self, device_id: str) -> None:
        for _ in range(self.retained.pop(device_id, 0)):
            self.release()


class Sessions:
    def __init__(self, factory: SessionFactory, idle_timeout: float) -> None:
        self.factory = factory
        self.idle_timeout = idle_timeout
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
