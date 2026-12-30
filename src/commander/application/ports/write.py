"""队列执行器使用的会话、授权和结算端口。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Protocol, runtime_checkable

from commander.domain.command import AcceptedCommand, CommandSpec
from core.application.protocol_contract import (
    ProtocolCapability,
    ProtocolWrite,
    ProtocolWriteResult,
)

OperationCheck = Callable[[CommandSpec, str], Awaitable[None]]

BeforeSend = Callable[[], Awaitable[None]]


class SendDeniedError(PermissionError):
    """The final authorization check failed before any transport handoff."""


class ExpiredBeforeSendError(SendDeniedError):
    """本地最终检查确认指令已过期且未交给设备执行。"""


class WriteSession(Protocol):
    """One device transport. Factory construction must not perform native I/O."""

    async def connect(self) -> None: ...

    def is_open(self) -> bool: ...

    def capabilities(self) -> frozenset[ProtocolCapability]: ...

    async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult: ...

    async def write_many(
        self, writes: Sequence[ProtocolWrite]
    ) -> tuple[ProtocolWriteResult, ...]: ...

    async def close(self) -> None: ...


@runtime_checkable
class AuthorizedWriteSession(Protocol):
    """Optional command-aware Port preserving the durable per-command identity."""

    async def write_authorized(
        self, command: AcceptedCommand, write: ProtocolWrite, *, before_send: BeforeSend
    ) -> ProtocolWriteResult: ...


@runtime_checkable
class ReplySession(Protocol):
    """仅原连接已返回的逐请求协议应答，不查询模拟器或重发。"""

    def acknowledged(self, command_id: str) -> bool: ...


@runtime_checkable
class SettlementSession(Protocol):
    """只读查询旧命令是否仍可能执行。"""

    async def write_settled(self, command_id: str) -> bool: ...


SessionFactory = Callable[[str], WriteSession]
