"""设备队列条目和同一授权范围内的连续批次选择。"""

import asyncio
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import islice

from commander.domain.command import AcceptedCommand, CommandSpec


@dataclass(slots=True)
class QueueEntry:
    command: AcceptedCommand
    deadline: float
    finished: asyncio.Future[None]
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
