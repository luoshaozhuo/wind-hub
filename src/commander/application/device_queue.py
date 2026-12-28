"""设备队列条目和同一授权范围内的连续批次选择。"""

import asyncio
import time
from collections import deque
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
    finished: asyncio.Future[None]
    replaceable: bool = False
    terminal_in_queue: bool = False
    gate_acquired: bool = False
    wakeup: asyncio.Event | None = None
    deadline_handle: asyncio.TimerHandle | None = None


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
            or member.finished.done()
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
            if not entry.finished.done():
                entry.finished.set_result(None)
        finally:
            if queue and queue[0] is entry:
                queue.popleft()
            if entry.deadline_handle is not None:
                entry.deadline_handle.cancel()
            if entry.finished.done():
                entries.pop(entry.command.command_id, None)
