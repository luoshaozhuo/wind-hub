"""设备队列条目和同一授权范围内的连续批次选择。"""

import asyncio
import time
from collections import Counter, deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import islice

from commander.domain.command import AcceptedCommand, CommandSpec
from core.application.protocol_contract import ProtocolWrite


@dataclass(slots=True)
class QueueEntry:
    command: AcceptedCommand
    write: ProtocolWrite
    deadline: float
    finished: asyncio.Future[None] | None = None
    done: bool = False
    replaceable: bool = False
    terminal_in_queue: bool = False
    gate_acquired: bool = False
    wakeup: asyncio.Event | None = None

    def reset(self, command: AcceptedCommand, write: ProtocolWrite, deadline: float) -> None:
        if not self.done or not self.gate_acquired:
            raise RuntimeError("cannot recycle active queue entry")
        self.command = command
        self.write = write
        self.deadline = deadline
        self.finished = None
        self.wakeup = None
        self.done = False
        self.gate_acquired = False
        self.terminal_in_queue = False

    def finish(self, error: Exception | None = None) -> None:
        self.done = True
        if self.finished is not None and not self.finished.done():
            if error is None:
                self.finished.set_result(None)
            else:
                self.finished.set_exception(error)


class QueueOccupancy:
    """同一准入锁内登记，实际移除时释放。每批在每台设备和全局各占一份。"""

    def __init__(self) -> None:
        self.global_batches: Counter[tuple[str, str]] = Counter()
        self.by_device: dict[str, Counter[tuple[str, str]]] = {}

    def add(self, command: AcceptedCommand) -> None:
        device = command.spec.device_id
        if device not in self.by_device:
            self.by_device[device] = Counter()
        key = (command.caller_id, command.request_id)
        self.by_device[device][key] += 1
        self.global_batches[key] += 1

    def remove(self, entry: QueueEntry) -> None:
        command = entry.command
        key = (command.caller_id, command.request_id)
        for batches in (self.by_device[command.spec.device_id], self.global_batches):
            if batches[key] == 1:
                del batches[key]
            else:
                batches[key] -= 1


def select_batch(
    queue: deque[QueueEntry], head: QueueEntry, limit: int, authorize: Callable[[CommandSpec], bool]
) -> tuple[QueueEntry, ...]:
    if limit == 1:
        return (head,)
    group = [head]
    for member in islice(queue, 1, limit):
        spec = member.command.spec
        if (
            member.terminal_in_queue
            or member.done
            or member.deadline <= time.monotonic()
            or member.command.caller_id != head.command.caller_id
            or member.command.request_id != head.command.request_id
            or member.deadline != head.deadline
            or spec.expires_at != head.command.spec.expires_at
            or spec.config_reference != head.command.spec.config_reference
            or (spec.expires_at is not None and spec.expires_at <= datetime.now(UTC))
            or not authorize(spec)
        ):
            break
        group.append(member)
    return tuple(group)


async def drain_device(
    queue: deque[QueueEntry],
    entries: dict[str, QueueEntry],
    occupancy: QueueOccupancy,
    execute: Callable[[QueueEntry], Awaitable[None]],
    fatal: Callable[[], bool],
    fail: Callable[[Exception], None],
) -> None:
    while queue:
        if fatal():
            return
        entry = queue[0]
        try:
            await execute(entry)
        except asyncio.CancelledError:
            fail(RuntimeError("device worker cancelled during command"))
            raise
        except Exception as exc:
            fail(exc)
            return
        else:
            if not entry.done:
                entry.finish()
        finally:
            if queue and queue[0] is entry:
                occupancy.remove(queue.popleft())
            if entry.done:
                entries.pop(entry.command.command_id, None)
