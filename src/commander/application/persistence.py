"""In-memory control results and bounded safety reservations."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections import defaultdict, deque
from collections.abc import Callable, Sequence
from concurrent.futures import Executor
from dataclasses import replace
from datetime import datetime
from itertools import islice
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
    utc_now,
    validate_transition,
)


class BufferedJournal:
    """事件循环内的有界当前结果与待提交安全状态。"""

    def __init__(
        self,
        *,
        maximum_events: int = 100_000,
        initial_sequence: int = 0,
        metrics: CommandMetrics | None = None,
        observe: Callable[[tuple[CommandResult, ...]], None] | None = None,
    ) -> None:
        if maximum_events <= 0 or initial_sequence < 0:
            raise ValueError("invalid buffer capacity or receive sequence")
        self._maximum = maximum_events
        self._observe = observe
        self._remaining: dict[tuple[str, str], int] = {}
        self._metrics = metrics
        self._sequence = initial_sequence
        self._identity = uuid4().int
        self._pending: deque[CommandResult] = deque()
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

    def _notify(self, key: tuple[str, str]) -> None:
        """每次终态转移只减一次，最后一项到达后按请求原序取快照。"""
        self._remaining[key] -= 1
        if self._remaining[key]:
            return
        del self._remaining[key]
        if self._observe:
            try:
                self._observe(tuple(self._results[i] for i in self._requests[key]))
            except Exception:
                self._observe = None
                logging.getLogger(__name__).exception("Commander request observer disabled")

    def _capacity(self, amount: int) -> None:
        if self._closed:
            raise RuntimeError("persistence queue closed")
        if len(self._pending) + self._reserved_total + amount > self._maximum:
            raise OverflowError("persistence queue full")

    def _add(self, result: CommandResult) -> None:
        command_id = result.command.command_id
        reserved = self._reserved.get(command_id, 0)
        if reserved:
            self._reserved[command_id] = reserved - 1
            self._reserved_total -= 1
        self._pending.append(result)
        self.urgent.set()
        self._pending_counts[command_id] += 1
        self._wake.set()

    def accept(
        self,
        specs: Sequence[CommandSpec],
        *,
        caller_id: str,
        request_id: str,
        continuous: bool = False,
    ) -> tuple[AcceptedCommand, ...]:
        if not specs or not caller_id.strip() or not request_id.strip():
            raise ValueError("nonempty batch, caller_id and request_id required")
        # 普通请求预留占位与终态，内存受理只为可能出现的未知结果预留联锁空间。
        reserve = 1 if continuous else 2
        self._capacity(reserve * len(specs))
        if len(self._results) + len(specs) > self._maximum:
            raise OverflowError("command result capacity exhausted")
        if continuous:
            self._cycles.add((caller_id, request_id))
        if self._sequence + len(specs) > (1 << 63) - 1:
            raise OverflowError("command receive sequence exhausted")
        request = self._requests[(caller_id, request_id)]
        self._remaining[caller_id, request_id] = len(specs)
        now = utc_now()
        accepted: list[AcceptedCommand] = []
        for spec in specs:
            self._sequence += 1
            command = AcceptedCommand(
                f"{self._identity ^ self._sequence:032x}",
                request_id,
                caller_id,
                spec,
                now,
                self._sequence,
            )
            self._reserved[command.command_id] = reserve
            self._reserved_total += reserve
            self._results[command.command_id] = CommandResult(
                command, CommandState.ACCEPTED, None, None, None, None, now
            )
            request.append(command.command_id)
            if not continuous:
                self._add(self._results[command.command_id])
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
        # 已接受的指令预留安全终态空间。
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
                previous.response_at,
            )
            if state in TERMINAL_STATES:
                key = (previous.command.caller_id, previous.command.request_id)
                self._notify(key)
                if key not in self._cycles or state is CommandState.UNKNOWN:
                    self._add(self._results[command_id])
                elif key not in self._remaining and all(
                    item not in self._pending_counts for item in self._requests[key]
                ):
                    self._evictable_requests.append(key)
                    self._trim()
                if self._metrics is not None and outcome is not None:
                    self._metrics.completed(outcome.value)
                self._reserved_total -= self._reserved.pop(command_id, 0)

    def record_dispatch(
        self, command_id: str, instant: datetime, response: datetime | None
    ) -> None:
        current = self._results.get(command_id)
        if current and current.state is CommandState.EXECUTING and current.dispatched_at is None:
            self._results[command_id] = replace(
                current, dispatched_at=instant, response_at=response
            )

    def get_cached(self, command_id: str) -> CommandResult | None:
        return self._results.get(command_id)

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
        """等待安全占位或联锁提交。"""
        while any(self._pending_counts.get(command_id, 0) for command_id in command_ids):
            self.urgent.set()
            self._persisted.clear()
            await self._persisted.wait()

    def pending_batch(self, limit: int) -> tuple[CommandResult, ...]:
        """不能拆开同一批请求的安全占位。"""
        iterator = iter(self._pending)
        batch = list(islice(iterator, limit))
        if batch and batch[-1].state is CommandState.ACCEPTED:
            c = batch[-1].command
            for item in iterator:
                if item.state is not CommandState.ACCEPTED or (
                    item.command.caller_id,
                    item.command.request_id,
                ) != (c.caller_id, c.request_id):
                    break
                batch.append(item)
        return tuple(batch)

    def confirm(self, count: int) -> None:
        affected: set[tuple[str, str]] = set()
        for _ in range(count):
            command_id = self._pending.popleft().command.command_id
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
        self._trim()

    def _trim(self) -> None:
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
    """单写线程提交当前安全状态，反复失败时关闭准入。"""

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

    async def _run(self) -> None:
        loop = asyncio.get_running_loop()
        failures = 0
        while not self._stopping or self._buffer.pending_count:
            if not self._buffer.pending_count:
                self._buffer.wake.clear()
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._buffer.wake.wait(), timeout=self._interval)
                continue
            if not self._stopping and self._buffer.pending_count < self._batch_size:
                # 短期合并终态写入。
                # 固定合并窗口（新请求不重置计时，避免持续细流饿死落盘）；
                # stop() 置位停机事件可立即中断窗口，无需等完整个 interval。
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._buffer.urgent.wait(), timeout=self._interval)
            self._buffer.urgent.clear()
            snapshot = self._buffer.pending_batch(self._batch_size)
            try:
                await loop.run_in_executor(self._writer, self._repository.save, snapshot)
            except Exception as exc:
                self._failed = exc
                failures += 1
                if failures >= 10:
                    raise
                await asyncio.sleep(min(self._interval * 2 ** (failures - 1), 0.25))
                continue
            failures = 0
            self._failed = None
            self._buffer.confirm(len(snapshot))

    async def stop(self, timeout: float) -> bool:
        self._stopping = True
        self._buffer.urgent.set()
        self._buffer.wake.set()
        if self._task is None:
            return True
        if self._task.done():
            # 任务可能已正常排空，异常或取消则必须
            # 返回 False，由服务映射 FAILED + __persistence_queue__。
            if not self._task.cancelled():
                exception = self._task.exception()
                if exception is None:
                    # 上次等待超时或取消后，后台任务可能已经正常完成排空。
                    return not self._buffer.pending_count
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
