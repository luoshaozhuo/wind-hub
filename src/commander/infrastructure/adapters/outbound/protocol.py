"""Commander 现场协议写入与应答核验。"""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime

from commander.application.ports.write import BeforeSend, ExpiredBeforeSendError, WriteSession
from commander.domain.command import AcceptedCommand
from core.application.protocol_contract import (
    ProtocolCapability,
    ProtocolWrite,
    ProtocolWriteResult,
    WriteOutcome,
)
from core.infrastructure.control_archive import timing_sink


class ProtocolSession:
    """使用原始连接的协议应答核验执行结果。"""

    def __init__(
        self,
        device_id: str,
        driver: WriteSession,
        *,
        protocol: str,
    ) -> None:
        # IEC104 的 ACT_CON 仅表示受理，不能用来替代 ACT_TERM。
        self._protocol = protocol
        self._acknowledged: str | None = None
        self._driver = driver
        self._device_id = device_id

    async def connect(self) -> None:
        await self._driver.connect()

    def is_open(self) -> bool:
        return self._driver.is_open()

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.WRITE})

    async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
        raise RuntimeError("protocol writes require a durable command identity")

    async def write_many(self, writes: Sequence[ProtocolWrite]) -> tuple[ProtocolWriteResult, ...]:
        raise RuntimeError("protocol writes require per-command identities")

    async def write_authorized(
        self, command: AcceptedCommand, write: ProtocolWrite, *, before_send: BeforeSend
    ) -> ProtocolWriteResult:
        begin = time.monotonic()
        self._acknowledged = None
        spec = command.spec
        if spec.device_id != self._device_id or not self.is_open():
            raise RuntimeError("device connection mismatch")
        if write.point != spec.point_id or write.before_execute is not None:
            raise ValueError("invalid prepared command point or callback")
        if spec.expires_at is not None and spec.expires_at <= datetime.now(UTC):
            raise ExpiredBeforeSendError("command expired before transport")
        await before_send()
        if self._protocol == "iec104":
            write = replace(write, before_execute=before_send)
        started = datetime.now(UTC)
        begin_ns = time.time_ns()
        handed = time.monotonic()
        try:
            result = await self._driver.write_one(write)
        finally:
            if archive := timing_sink("COMMANDER"):
                archive.timing(
                    device=self._device_id,
                    signal="protocol_write",
                    at=begin_ns,
                    revision=spec.config_reference,
                    request=command.request_id,
                    command=command.command_id,
                    detail={
                        "T22": str(begin_ns),
                        "T23": str(time.time_ns()),
                        "point": spec.point_id,
                    },
                )
            logging.getLogger(__name__).debug(
                "Protocol write device=%s command=%s point=%s prepare_ms=%.3f driver_ms=%.3f",
                self._device_id,
                command.command_id,
                spec.point_id,
                (handed - begin) * 1000,
                (time.monotonic() - handed) * 1000,
            )
        # 原连接同设备串行。迟到的有效协议应答只证明此次 I/O 已终结。
        if (
            (self._protocol in {"modbus", "ads"} or result.termination_confirmed)
            and result.point_id == write.point == spec.point_id
            and result.outcome is WriteOutcome.CONFIRMED_SUCCESS
            and result.dispatched_at is not None
            and result.dispatched_at.tzinfo is not None
            and started <= result.dispatched_at <= datetime.now(UTC)
        ):
            self._acknowledged = command.command_id
        return result

    def acknowledged(self, command_id: str) -> bool:
        return self._acknowledged == command_id

    async def close(self) -> None:
        await self._driver.close()
