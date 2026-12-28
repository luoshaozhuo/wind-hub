"""In-memory command lifecycle with asynchronous durable-history lookups."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from concurrent.futures import Executor
from datetime import datetime
from functools import partial
from typing import Any, TypeVar

from commander.application.persistence import BufferedJournal
from commander.application.ports.journal import JournalPort
from commander.domain.command import (
    AcceptedCommand,
    CommandOutcome,
    CommandResult,
    CommandSpec,
    CommandState,
    Feedback,
)

_T = TypeVar("_T")


class CommandControl:
    """Keep volatile command state; await durable T1 before allowing device I/O."""

    def __init__(
        self,
        repository: JournalPort,
        writer: Executor,
        buffer: BufferedJournal,
        *,
        accept_timeout: float = 10.0,
    ) -> None:
        if accept_timeout <= 0:
            raise ValueError("accept_timeout must be positive")
        self._repository = repository
        self._writer = writer
        self._buffer = buffer
        self._accept_timeout = accept_timeout
        self._last_output: dict[tuple[str, str], str] = {}

    async def _run(self, method: Callable[..., _T], *args: Any, **kwargs: Any) -> _T:
        loop = asyncio.get_running_loop()
        work = loop.run_in_executor(self._writer, partial(method, *args, **kwargs))
        try:
            return await asyncio.shield(work)
        except asyncio.CancelledError:
            await work
            raise

    async def accept(
        self,
        commands: Sequence[CommandSpec],
        *,
        caller_id: str,
        request_id: str,
        operator_id: str | None = None,
        trace_id: str | None = None,
    ) -> tuple[AcceptedCommand, ...]:
        accepted = self._buffer.accept(
            commands,
            caller_id=caller_id,
            request_id=request_id,
            operator_id=operator_id,
            trace_id=trace_id,
        )
        # An acknowledged control must have a durable request identity before
        # any caller can schedule physical I/O.
        try:
            await asyncio.wait_for(
                self._buffer.wait_persisted([command.command_id for command in accepted]),
                timeout=self._accept_timeout,
            )
        except TimeoutError:
            # Nothing has been queued or sent. Preserve a conservative
            # terminal event even if the asynchronous T1 flush later succeeds.
            self._buffer.transition_many(
                tuple(
                    (
                        command.command_id,
                        CommandState.INTERRUPTED,
                        CommandOutcome.NOT_SENT,
                        "PERSISTENCE_TIMEOUT",
                    )
                    for command in accepted
                )
            )
            raise
        return accepted

    async def connecting(self, command_id: str) -> None:
        self._buffer.transition(command_id, CommandState.CONNECTING)

    async def executing(self, command_id: str) -> None:
        self._buffer.transition(command_id, CommandState.EXECUTING)

    async def begin_write(self, command: AcceptedCommand) -> None:
        """同址切换只和本地日志同步，绝不等待遥测或旧确认任务。"""
        target = command.spec.device_id, command.spec.point_id
        previous = self._last_output.get(target)
        if previous:
            await asyncio.wait_for(self._buffer.wait_persisted([previous]), self._accept_timeout)
        await self._run(self._repository.close_observation, *target, command.command_id)
        self._last_output[target] = command.command_id

    def record_dispatch(self, command_id: str, instant: datetime) -> None:
        self._buffer.record_dispatch(command_id, instant)

    async def executing_many(self, command_ids: Sequence[str]) -> None:
        self._buffer.transition_many(
            tuple((command_id, CommandState.EXECUTING, None, None) for command_id in command_ids)
        )

    async def complete_many(
        self,
        changes: Sequence[tuple[str, CommandState, CommandOutcome, str | None]],
    ) -> None:
        self._buffer.transition_many(changes)

    async def complete(
        self,
        command_id: str,
        state: CommandState,
        *,
        outcome: CommandOutcome,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        self._buffer.transition(
            command_id,
            state,
            outcome=outcome,
            error_code=error_code,
            error_message=error_message,
        )

    async def get_command(self, command_id: str) -> CommandResult | None:
        cached = self._buffer.get_cached(command_id)
        if cached is not None:
            return cached
        return await self._run(self._repository.get, command_id)

    async def get_request(self, request_id: str, caller_id: str) -> tuple[CommandResult, ...]:
        cached = self._buffer.get_request_cached(request_id, caller_id)
        if cached is not None:
            # A provisional in-memory T1 must never appear as accepted
            # before its batch is durably committed.
            await asyncio.wait_for(
                self._buffer.wait_persisted([item.command.command_id for item in cached]),
                timeout=self._accept_timeout,
            )
            return self._buffer.get_request_cached(request_id, caller_id) or cached
        return await self._run(self._repository.get_request, request_id, caller_id)

    async def pending_unknown(self, device_id: str) -> tuple[str, ...]:
        return await self._run(self._repository.unknown_commands_for_device, device_id)

    async def feedback_pending(self, after: str, limit: int) -> tuple[CommandResult, ...]:
        return await self._run(self._repository.feedback_pending, after, limit)

    async def feedback(self, command_id: str) -> Feedback | None:
        return await self._run(self._repository.feedback, command_id)

    async def append_feedback(self, command_id: str, evidence: Feedback) -> None:
        await self._run(self._repository.append_feedback, command_id, evidence)

    async def append_feedback_many(self, updates: tuple[tuple[str, Feedback], ...]) -> None:
        await self._run(self._repository.append_feedback_many, updates)

    async def has_settlement(self, command_id: str) -> bool:
        return await self._run(self._repository.has_settlement, command_id)

    async def commit_settlement(self, device_id: str, command_ids: tuple[str, ...]) -> None:
        # 终态先落盘，避免迟到的写后日志再次建立已经解除的阻断。
        await asyncio.wait_for(self._buffer.wait_persisted(command_ids), self._accept_timeout)
        await self._run(self._repository.commit_settlement, device_id, command_ids)

    async def recover(self) -> tuple[str, ...]:
        return await self._run(self._repository.recover)
