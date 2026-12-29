"""In-memory command state and bounded write-behind journal."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections import defaultdict, deque
from collections.abc import Sequence
from concurrent.futures import Executor
from dataclasses import replace
from datetime import datetime
from functools import partial
from itertools import islice
from typing import Any, NamedTuple
from uuid import uuid4

from commander.application.metrics import CommandMetrics
from commander.application.ports.journal import JournalPort
from commander.domain.command import (
    TERMINAL_STATES,
    AcceptedCommand,
    CommandOutcome,
    CommandResult,
    CommandSpec,
    CommandState,
    request_fingerprint,
    utc_now,
    validate_transition,
)


class AdmissionDetails(NamedTuple):
    specs: tuple[CommandSpec, ...]
    operator_id: str | None
    trace_id: str | None


class PendingEvent(NamedTuple):
    """只引用发生时的不可变结果，后台写入不读取主循环的实时状态。"""

    result: CommandResult
    admission: AdmissionDetails | None = None
    request_index: int = 0
    task_id: str = ""


def _encoded(events: Sequence[PendingEvent]) -> tuple[dict[str, Any], ...]:
    """完整受理批只计算一次指纹，重试沿用同一命令身份和发生时刻。"""
    rows: list[dict[str, Any]] = []
    fingerprint = ""
    for event in events:
        result = event.result
        command = result.command
        state = result.state
        kind = "COMPLETED" if state in TERMINAL_STATES else state.value
        row: dict[str, Any] = {
            "event_id": f"{command.command_id}:{kind}",
            "command_id": command.command_id,
            "event_type": kind,
            "occurred_at": (result.updated_at or command.received_at).isoformat(),
            "state": state.value,
        }
        if (details := event.admission) is not None:
            if event.request_index == 0:
                fingerprint = request_fingerprint(details.specs)
            spec = command.spec
            row.update(
                request_id=command.request_id,
                caller_id=command.caller_id,
                operator_id=details.operator_id,
                trace_id=details.trace_id,
                device_id=spec.device_id,
                task_id=event.task_id,
                point_id=spec.point_id,
                config_reference=spec.config_reference,
                receive_seq=command.receive_seq,
                requested_value=json.dumps(spec.value, allow_nan=False),
                detail_json=json.dumps(
                    {
                        "expires_at": spec.expires_at.isoformat() if spec.expires_at else None,
                        "operation_id": spec.operation_id,
                        "request_fingerprint": fingerprint,
                        "request_index": event.request_index,
                    }
                ),
            )
        else:
            dispatched = result.dispatched_at
            row.update(
                outcome=result.outcome.value if result.outcome else None,
                error_code=result.error_code,
                error_message=result.error_message,
                detail_json=json.dumps({"dispatched_at": dispatched.isoformat()})
                if dispatched
                else None,
            )
        rows.append(row)
    return tuple(rows)


class BufferedJournal:
    """Event-loop-owned volatile state with bounded pending durable events.

    Caller owns all mutations on the asyncio loop. Only snapshots are passed to
    the SQLite writer; the writer never accesses this mutable state.
    """

    def __init__(
        self,
        *,
        maximum_events: int = 100_000,
        initial_sequence: int = 0,
        metrics: CommandMetrics | None = None,
        task_ids: dict[str, str] | None = None,
    ) -> None:
        if maximum_events <= 0 or initial_sequence < 0:
            raise ValueError("invalid buffer capacity or receive sequence")
        self._maximum = maximum_events
        self._metrics = metrics
        self._task_ids = task_ids or {}
        self._sequence = initial_sequence
        self._identity = uuid4().int
        self._pending: deque[PendingEvent] = deque()
        self._pending_counts: dict[str, int] = defaultdict(int)
        self._evictable_requests: deque[tuple[str, str]] = deque()
        self._cache_limit = 2048
        self._cycles: set[tuple[str, str]] = set()
        self._results: dict[str, CommandResult] = {}
        self._requests: dict[tuple[str, str], list[str]] = defaultdict(list)
        self._persisted = asyncio.Event()
        self._reserved: dict[str, int] = {}
        self._reserved_total = 0
        self._wake = asyncio.Event()
        self.urgent = asyncio.Event()
        self._closed = False

    @property
    def operational(self) -> bool:
        return not self._closed

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    def _capacity(self, amount: int) -> None:
        if self._closed:
            raise RuntimeError("persistence queue closed")
        if len(self._pending) + self._reserved_total + amount > self._maximum:
            raise OverflowError("persistence queue full")

    def _add(self, event: PendingEvent) -> None:
        command_id = event.result.command.command_id
        reserved = self._reserved.get(command_id, 0)
        if reserved:
            self._reserved[command_id] = reserved - 1
            self._reserved_total -= 1
        self._pending.append(event)
        if event.admission is not None or event.result.state in TERMINAL_STATES:
            self.urgent.set()
        self._pending_counts[command_id] += 1
        self._wake.set()

    def accept(
        self,
        specs: Sequence[CommandSpec],
        *,
        caller_id: str,
        request_id: str,
        operator_id: str | None = None,
        trace_id: str | None = None,
    ) -> tuple[AcceptedCommand, ...]:
        if not specs or not caller_id.strip() or not request_id.strip():
            raise ValueError("nonempty batch, caller_id and request_id required")
        # Reserve T1, optional CONNECTING, T2 and T3 for every command.
        self._capacity(4 * len(specs))
        if self._sequence + len(specs) > (1 << 63) - 1:
            raise OverflowError("command receive sequence exhausted")
        details = AdmissionDetails(tuple(specs), operator_id, trace_id)
        request = self._requests[(caller_id, request_id)]
        now = utc_now()
        accepted: list[AcceptedCommand] = []
        for index, spec in enumerate(specs):
            self._sequence += 1
            command = AcceptedCommand(
                f"{self._identity ^ self._sequence:032x}",
                request_id,
                caller_id,
                spec,
                now,
                self._sequence,
            )
            self._reserved[command.command_id] = 4
            self._reserved_total += 4
            self._results[command.command_id] = CommandResult(
                command, CommandState.ACCEPTED, None, None, None, None, now
            )
            request.append(command.command_id)
            self._add(
                PendingEvent(
                    self._results[command.command_id],
                    details,
                    index,
                    self._task_ids.get(spec.device_id, ""),
                )
            )
            accepted.append(command)
        if self._metrics is not None:
            self._metrics.accepted(len(accepted))
        return tuple(accepted)

    def transition(
        self,
        command_id: str,
        state: CommandState,
        *,
        outcome: CommandOutcome | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        self.transition_many(((command_id, state, outcome, error_code, error_message),))

    def transition_many(
        self,
        changes: Sequence[
            tuple[str, CommandState, CommandOutcome | None, str | None]
            | tuple[str, CommandState, CommandOutcome | None, str | None, str | None]
        ],
    ) -> None:
        if not changes:
            raise ValueError("empty transition batch")
        # Every accepted command owns reserved T2/T3 capacity.
        if len({change[0] for change in changes}) != len(changes):
            raise ValueError("duplicate transition")
        for change in changes:
            current = self._results[change[0]]
            validate_transition(current.state, change[1], change[2])
        now = utc_now()
        for change in changes:
            command_id = change[0]
            state = change[1]
            outcome = change[2]
            error_code = change[3]
            message = change[4] if len(change) == 5 else None
            previous = self._results[command_id]
            self._results[command_id] = CommandResult(
                previous.command,
                state,
                outcome,
                error_code,
                message,
                now if state in TERMINAL_STATES else None,
                now,
                previous.dispatched_at,
            )
            self._add(PendingEvent(self._results[command_id]))
            if state in TERMINAL_STATES:
                if self._metrics is not None and outcome is not None:
                    self._metrics.completed(outcome.value)
                self._reserved_total -= self._reserved.pop(command_id, 0)

    def record_dispatch(self, command_id: str, instant: datetime) -> None:
        current = self._results.get(command_id)
        if current and current.state is CommandState.EXECUTING and current.dispatched_at is None:
            self._results[command_id] = replace(current, dispatched_at=instant)

    def get_cached(self, command_id: str) -> CommandResult | None:
        return self._results.get(command_id)

    def mark_cycle(self, caller: str, request: str) -> None:
        self._cycles.add((caller, request))

    def is_cycle(self, caller: str, request: str) -> bool:
        return (caller, request) in self._cycles

    def get_request_cached(
        self, request_id: str, caller_id: str
    ) -> tuple[CommandResult, ...] | None:
        ids = self._requests.get((caller_id, request_id))
        if ids is None or any(item not in self._results for item in ids):
            return None
        return tuple(self._results[item] for item in ids)

    async def wait_persisted(self, command_ids: Sequence[str]) -> None:
        """Wait until all accepted T1 events have committed to SQLite."""
        while any(self._pending_counts.get(command_id, 0) for command_id in command_ids):
            self.urgent.set()
            self._persisted.clear()
            await self._persisted.wait()

    def snapshot(self, limit: int) -> tuple[dict[str, Any], ...]:
        """Keep every T1 item of a submitted request in one SQLite transaction."""
        return _encoded(self.pending_batch(limit))

    def pending_batch(self, limit: int) -> tuple[PendingEvent, ...]:
        iterator = iter(self._pending)
        batch = list(islice(iterator, limit))
        if batch and (details := batch[-1].admission) is not None:
            for event in iterator:
                if event.admission is not details:
                    break
                batch.append(event)
        return tuple(batch)

    def confirm(self, count: int) -> None:
        affected: set[tuple[str, str]] = set()
        for _ in range(count):
            command_id = self._pending.popleft().result.command.command_id
            self._pending_counts[command_id] -= 1
            if self._pending_counts[command_id] == 0:
                del self._pending_counts[command_id]
                command = self._results.get(command_id)
                if command is not None:
                    affected.add((command.command.caller_id, command.command.request_id))
        self._persisted.set()
        for request_key in affected:
            commands = self._requests.get(request_key, [])
            if commands and all(
                command_id not in self._pending_counts
                and self._results[command_id].state in TERMINAL_STATES
                for command_id in commands
            ):
                self._evictable_requests.append(request_key)
        while len(self._results) > self._cache_limit and self._evictable_requests:
            request_key = self._evictable_requests.popleft()
            if request_key in self._cycles:
                keys = self._requests[request_key]
                if any(
                    (expiry := self._results[k].command.spec.expires_at) and expiry > utc_now()
                    for k in keys
                ):
                    self._evictable_requests.appendleft(request_key)
                    break
                self._cycles.discard(request_key)
            for command_id in self._requests.pop(request_key, []):
                self._results.pop(command_id, None)
                self._reserved.pop(command_id, None)

    @property
    def wake(self) -> asyncio.Event:
        return self._wake

    def close(self) -> None:
        self._closed = True
        self._wake.set()


class PersistenceWorker:
    """Periodically flush immutable event batches via one SQLite writer."""

    def __init__(
        self,
        buffer: BufferedJournal,
        repository: JournalPort,
        writer: Executor,
        *,
        interval: float = 0.05,
        batch_size: int = 500,
    ) -> None:
        if interval <= 0 or batch_size <= 0:
            raise ValueError("invalid persistence worker interval or batch size")
        self._buffer = buffer
        self._repository = repository
        self._writer = writer
        self._interval = interval
        self._batch_size = batch_size
        self._task: asyncio.Task[None] | None = None
        self._stopping = False

        self._failed: Exception | None = None

    @property
    def failure(self) -> Exception | None:
        return self._failed

    @property
    def operational(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="commander:persistence")

    def _write(self, events: tuple[PendingEvent, ...]) -> None:
        self._repository.append_events(_encoded(events))

    async def _run(self) -> None:
        loop = asyncio.get_running_loop()
        while not self._stopping or self._buffer.pending_count:
            if not self._buffer.pending_count:
                self._buffer.wake.clear()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._buffer.wake.wait(), timeout=self._interval)
                continue
            if not self._stopping and self._buffer.pending_count < self._batch_size:
                # Coalesce independent command events before one SQLite COMMIT.
                # 固定合并窗口（新事件不重置计时，避免持续细流饿死落盘）；
                # stop() 置位停机事件可立即中断窗口，无需等完整个 interval。
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._buffer.urgent.wait(), timeout=self._interval)
            self._buffer.urgent.clear()
            snapshot = self._buffer.pending_batch(self._batch_size)
            try:
                await loop.run_in_executor(self._writer, partial(self._write, snapshot))
            except Exception as exc:
                self._failed = exc
                await asyncio.sleep(self._interval)
                continue
            self._failed = None
            self._buffer.confirm(len(snapshot))

    async def stop(self, timeout: float) -> bool:
        self._stopping = True
        self._buffer.urgent.set()
        self._buffer.wake.set()
        if self._task is None:
            return True
        if self._task.done():
            # 任务已异常退出：等待它只会抛 CancelledError；停机路径必须
            # 如实返回 False，由服务映射 FAILED + __persistence_queue__。
            if not self._task.cancelled():
                exception = self._task.exception()
                if isinstance(exception, Exception):
                    self._failed = exception
            return False
        try:
            await asyncio.wait_for(asyncio.shield(self._task), timeout)
        except TimeoutError:
            return False
        except Exception as exc:
            self._failed = exc
            return False
        return True
