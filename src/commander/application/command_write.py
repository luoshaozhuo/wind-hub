"""下发前再鉴权，跟踪逐项发送进度与不可判回执。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

from commander.application.control import CommandControl
from commander.application.ports.write import (
    AuthorizedWriteSession,
    OperationCheck,
    SendDeniedError,
    WriteSession,
)
from commander.domain.command import (
    AcceptedCommand,
    CommandSpec,
)
from core.application.protocol_contract import (
    ProtocolCapability,
    ProtocolWrite,
    ProtocolWriteResult,
    WriteOutcome,
)
from core.application.write_window import write_window


class SerialWriteError(Exception):
    def __init__(
        self,
        results: tuple[ProtocolWriteResult, ...],
        cause: Exception,
        *,
        current_unconfirmed: bool,
    ) -> None:
        super().__init__(str(cause))
        self.results = results
        self.cause = cause
        self.current_unconfirmed = current_unconfirmed


class CommandWriter:
    def __init__(
        self,
        control: CommandControl,
        authorize: Callable[[CommandSpec], bool],
        operation_check: OperationCheck | None,
        clock: Callable[[], float],
    ) -> None:
        self._control = control
        self._clock = clock
        self._authorize = authorize
        self._operation_check = operation_check

    async def check_operation(self, spec: CommandSpec, caller: str) -> None:
        if spec.operation_id is None and caller != "web_operator":
            return
        if self._operation_check is None or not spec.operation_id:
            raise PermissionError("approved operation is required")
        await self._operation_check(spec, caller)

    async def _before_send(
        self, command: AcceptedCommand, stop: asyncio.Event, deadline: float
    ) -> None:
        spec = command.spec
        await self.check_operation(spec, command.caller_id)
        if (
            not self._authorize(spec)
            or stop.is_set()
            or self._clock() >= deadline
            or (spec.expires_at is not None and spec.expires_at <= datetime.now(UTC))
        ):
            raise PermissionError("command no longer authorized")

    async def write_group(
        self,
        session: WriteSession,
        writes: tuple[ProtocolWrite, ...],
        progress: list[ProtocolWriteResult],
        commands: tuple[AcceptedCommand, ...],
        stop_unstarted: asyncio.Event,
        started_count: list[int],
        write_deadline: float,
        next_transaction: Callable[[], float],
    ) -> tuple[ProtocolWriteResult, ...]:
        """Native batch for real devices; command-aware calls retain idempotent identity."""
        if any(not self._authorize(command.spec) for command in commands):
            raise SerialWriteError(
                (), PermissionError("task authorization revoked"), current_unconfirmed=False
            )
        authorized = session if isinstance(session, AuthorizedWriteSession) else None
        if (
            authorized is None
            and all(not command.spec.operation_id for command in commands)
            and len(writes) > 1
            and ProtocolCapability.WRITE_MANY in session.capabilities()
        ):
            started_count[0] = len(writes)
            results = await session.write_many(writes)
            if len(results) == len(writes):
                for command, write, result in zip(commands, writes, results, strict=True):
                    if result.point_id == write.point and result.dispatched_at:
                        self._control.record_dispatch(command.command_id, result.dispatched_at)
            return results
        for write, command in zip(writes, commands, strict=True):
            if stop_unstarted.is_set() or self._clock() >= write_deadline:
                # Only completed writes can be confirmed. Unstarted suffix
                # must not be sent even if asyncio.wait_for has not resumed.
                raise SerialWriteError(
                    tuple(progress),
                    TimeoutError("serial write deadline exceeded"),
                    current_unconfirmed=False,
                )
            if progress:
                write_deadline = next_transaction()
            if not self._authorize(command.spec):
                raise SerialWriteError(
                    tuple(progress),
                    PermissionError("task authorization revoked"),
                    current_unconfirmed=False,
                )

            async def check(
                item: AcceptedCommand = command, deadline: float = write_deadline
            ) -> None:
                try:
                    await self._before_send(item, stop_unstarted, deadline)
                    if (
                        not self._authorize(item.spec)
                        or stop_unstarted.is_set()
                        or self._clock() >= deadline
                        or (
                            item.spec.expires_at is not None
                            and item.spec.expires_at <= datetime.now(UTC)
                        )
                    ):
                        raise PermissionError("write expired or revoked before handoff")
                except PermissionError as exc:
                    raise SendDeniedError("permission revoked") from exc

                # 只读预检可能先耗尽预算。通过最后一道发送检查后才有写入风险。
                # 已返回的预检失败也占一个批次位置，不能用实际发送次数作索引。
                started_count[0] = len(progress) + 1

            try:

                def valid(
                    deadline: float = write_deadline, item: AcceptedCommand = command
                ) -> bool:
                    return (
                        not stop_unstarted.is_set()
                        and self._clock() < deadline
                        and (
                            item.spec.expires_at is None or datetime.now(UTC) < item.spec.expires_at
                        )
                    )

                with write_window(valid):
                    if authorized is not None:
                        result = await authorized.write_authorized(
                            command, write, before_send=check
                        )
                    else:
                        await check()
                        result = await session.write_one(write)
            except SendDeniedError as exc:
                raise SerialWriteError(tuple(progress), exc, current_unconfirmed=False) from exc
            except Exception as exc:
                raise SerialWriteError(tuple(progress), exc, current_unconfirmed=True) from exc
            if result.point_id == write.point and result.dispatched_at:
                self._control.record_dispatch(command.command_id, result.dispatched_at)
            progress.append(result)
            if result.outcome is WriteOutcome.UNKNOWN:
                raise SerialWriteError(
                    tuple(progress),
                    RuntimeError("unknown serial write"),
                    current_unconfirmed=False,
                )
        return tuple(progress)
