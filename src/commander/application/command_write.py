"""下发前再鉴权，跟踪逐项发送进度与不可判回执。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

from commander.application.control import CommandControl
from commander.application.ports.write import (
    AuthorizedWriteSession,
    ExpiredBeforeSendError,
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


class WriteBudget:
    """同一设备工作任务独占。计时到期只发布终态，不取消原生 I/O。"""

    def __init__(self, timeout: float, clock: Callable[[], float]) -> None:
        self._clock = clock
        self._alarm = 0.0
        self.loop = asyncio.get_running_loop()
        self.timeout = timeout
        self.progress: list[ProtocolWriteResult] = []
        self.started = 0
        self.stopped = True
        self.deadline = 0.0
        self._timer: asyncio.TimerHandle | None = None
        self._on_timeout: Callable[[], None] | None = None

    def begin(self, on_timeout: Callable[[], None]) -> None:
        self.started = 0
        self.stopped = False
        self._on_timeout = on_timeout
        self.renew()

    def renew(self) -> None:
        self.deadline = self._clock() + self.timeout
        self._alarm = self.loop.time() + self.timeout
        if self._timer is None:
            self._timer = self.loop.call_at(self._alarm, self._check)

    def _check(self) -> None:
        if self.loop.time() < self._alarm:
            self._timer = self.loop.call_at(self._alarm, self._check)
        else:
            self.expire()

    def expire(self) -> None:
        if not self.stopped and self._on_timeout is not None:
            self.stopped = True
            self._on_timeout()

    @property
    def expired(self) -> bool:
        return self.stopped or self.loop.time() >= self._alarm

    def check_return(self) -> None:
        # 事件循环可能先恢复协议协程，后执行已到期的定时回调。
        if self.expired:
            self.expire()
            raise TimeoutError("late protocol return")

    def clear(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._on_timeout = None
        self.progress.clear()
        self.stopped = True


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
        self, command: AcceptedCommand, budget: WriteBudget, deadline: float
    ) -> None:
        spec = command.spec
        await self.check_operation(spec, command.caller_id)
        if spec.expires_at is not None and spec.expires_at <= datetime.now(UTC):
            raise ExpiredBeforeSendError("expired")
        if not self._authorize(spec) or budget.stopped or self._clock() >= deadline:
            raise PermissionError("command no longer authorized")

    async def write_group(
        self,
        session: WriteSession,
        writes: tuple[ProtocolWrite, ...],
        budget: WriteBudget,
        commands: tuple[AcceptedCommand, ...],
    ) -> tuple[ProtocolWriteResult, ...]:
        """在设备工作任务中直接写入，保留逐事务的最后授权检查。"""
        progress = budget.progress
        write_deadline = budget.deadline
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
            if (
                budget.stopped
                or self._clock() >= write_deadline
                or any(
                    c.spec.expires_at is not None and c.spec.expires_at <= datetime.now(UTC)
                    for c in commands
                )
            ):
                raise SerialWriteError(
                    (),
                    (
                        ExpiredBeforeSendError("expired")
                        if commands[0].spec.expires_at is not None
                        and commands[0].spec.expires_at <= datetime.now(UTC)
                        else PermissionError("batch expired before handoff")
                    ),
                    current_unconfirmed=False,
                )
            budget.started = len(writes)
            results = await session.write_many(writes)
            budget.check_return()
            if len(results) == len(writes):
                for command, write, result in zip(commands, writes, results, strict=True):
                    if result.point_id == write.point and result.dispatched_at:
                        self._control.record_dispatch(
                            command.command_id,
                            result.dispatched_at,
                            datetime.now(UTC)
                            if result.outcome is not WriteOutcome.UNKNOWN
                            else None,
                        )
            return results
        for write, command in zip(writes, commands, strict=True):
            if budget.stopped or self._clock() >= write_deadline:
                # Only completed writes can be confirmed. Unstarted suffix
                # must not be sent even if the deadline callback is delayed.
                raise SerialWriteError(
                    tuple(progress),
                    TimeoutError("serial write deadline exceeded"),
                    current_unconfirmed=False,
                )
            if progress:
                budget.renew()
                write_deadline = budget.deadline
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
                    await self._before_send(item, budget, deadline)
                except ExpiredBeforeSendError:
                    raise
                except PermissionError as exc:
                    raise SendDeniedError("permission revoked") from exc

                # 只读预检可能先耗尽预算。通过最后一道发送检查后才有写入风险。
                # 已返回的预检失败也占一个批次位置，不能用实际发送次数作索引。
                budget.started = len(progress) + 1

            try:

                def valid(
                    deadline: float = write_deadline, item: AcceptedCommand = command
                ) -> bool:
                    return (
                        not budget.stopped
                        and budget.deadline == deadline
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
            budget.check_return()
            if result.point_id == write.point and result.dispatched_at:
                self._control.record_dispatch(
                    command.command_id,
                    result.dispatched_at,
                    datetime.now(UTC) if result.outcome is not WriteOutcome.UNKNOWN else None,
                )
            progress.append(result)
            if result.outcome is WriteOutcome.UNKNOWN:
                raise SerialWriteError(
                    tuple(progress),
                    RuntimeError("unknown serial write"),
                    current_unconfirmed=False,
                )
        return tuple(progress)
