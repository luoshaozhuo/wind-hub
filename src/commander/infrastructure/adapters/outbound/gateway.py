"""Commander 标准协议写入和一次性许可。"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from commander.application.ports.write import BeforeSend, WriteSession
from commander.application.settings import PermitTarget
from commander.domain.command import AcceptedCommand, CommandSpec
from contracts import common_pb2
from contracts import industrial_gateway_pb2 as gateway
from contracts import industrial_gateway_pb2_grpc as gateway_rpc
from contracts.scalar_codec import encode_scalar
from core.application.protocol_contract import (
    ProtocolCapability,
    ProtocolWrite,
    ProtocolWriteResult,
    WriteOutcome,
)
from core.infrastructure.service_endpoint import validate_service_endpoint


class ProtocolSession:
    """工业应答决定写入结果，G2 的附加许可不触发写入。"""

    def __init__(
        self,
        device_id: str,
        target: PermitTarget | None,
        driver: WriteSession,
        prepare: Callable[[CommandSpec], ProtocolWrite],
        *,
        protocol: str,
    ) -> None:
        # IEC104 的 ACT_CON 仅表示受理，不能用来替代 ACT_TERM。
        self._protocol = protocol
        self._acknowledged: str | None = None
        self._driver = driver
        self._prepare = prepare
        self._device_id = device_id
        self._target = target
        self._channel: grpc.aio.Channel | None = None
        self._client: gateway_rpc.IndustrialGatewayServiceAsyncStub | None = None
        self._metadata: tuple[tuple[str, str], ...] = ()

    async def connect(self) -> None:
        if not self._driver.is_open():
            await self._driver.connect()
        if self._target is None or self._client is not None:
            return
        validate_service_endpoint(self._target.endpoint)
        token = os.environ.get(self._target.token_env, "")
        if len(token) < 32 or not token.isascii() or any(not 33 <= ord(ch) <= 126 for ch in token):
            raise ValueError("simulation Gateway token is missing or invalid")
        channel = grpc.aio.insecure_channel(self._target.endpoint)
        try:
            await asyncio.wait_for(channel.channel_ready(), timeout=3.0)
        except BaseException:
            await channel.close()
            raise
        self._channel = channel
        self._metadata = (("authorization", f"Bearer {token}"),)
        self._client = gateway_rpc.IndustrialGatewayServiceStub(channel)

    def is_open(self) -> bool:
        return self._driver.is_open() and (self._target is None or self._client is not None)

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.WRITE})

    async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
        raise RuntimeError("protocol writes require a durable command identity")

    async def write_many(self, writes: Sequence[ProtocolWrite]) -> tuple[ProtocolWriteResult, ...]:
        raise RuntimeError("protocol writes require per-command identities")

    async def write_authorized(
        self, command: AcceptedCommand, *, before_send: BeforeSend
    ) -> ProtocolWriteResult:
        begin = time.monotonic()
        self._acknowledged = None
        spec = command.spec
        if spec.device_id != self._device_id or not self.is_open():
            raise RuntimeError("device connection mismatch")
        write = self._prepare(spec)
        expiry = spec.expires_at or datetime.now(UTC) + timedelta(seconds=3)
        if expiry <= datetime.now(UTC):
            return ProtocolWriteResult(spec.point_id, WriteOutcome.CONFIRMED_FAILURE, "EXPIRED")
        if self._target is not None:
            client = self._client
            assert client is not None
            try:
                info = await client.GetGateway(
                    common_pb2.ObjectId(id=self._target.gateway_id),
                    timeout=min(3, (expiry - datetime.now(UTC)).total_seconds()),
                    metadata=self._metadata,
                )
                if not info.gateway.revision.strip() or datetime.now(UTC) >= expiry:
                    return ProtocolWriteResult(
                        spec.point_id, WriteOutcome.CONFIRMED_FAILURE, "PERMIT_UNAVAILABLE"
                    )
                stamp = Timestamp()
                stamp.FromDatetime(expiry)
                response = await client.PrepareProtocolWrite(
                    gateway.ProtocolWritePermit(
                        gateway_id=self._target.gateway_id,
                        device_id=spec.device_id,
                        point_id=spec.point_id,
                        value=encode_scalar(spec.value),
                        wire_value=encode_scalar(write.value),
                        request_id=command.command_id,
                        expected_revision=info.gateway.revision,
                        expires_at=stamp,
                    ),
                    timeout=(expiry - datetime.now(UTC)).total_seconds(),
                    metadata=self._metadata,
                )
            except grpc.aio.AioRpcError as exc:
                return ProtocolWriteResult(
                    spec.point_id, WriteOutcome.CONFIRMED_FAILURE, exc.code().name
                )
            if not response.accepted or response.request_id != command.command_id:
                return ProtocolWriteResult(
                    spec.point_id, WriteOutcome.CONFIRMED_FAILURE, "PERMIT_REJECTED"
                )
        await before_send()
        if self._protocol == "iec104":
            write = replace(write, before_execute=before_send)
        started = datetime.now(UTC)
        handed = time.monotonic()
        try:
            result = await self._driver.write_one(write)
        finally:
            logging.getLogger(__name__).info(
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
        try:
            await self._driver.close()
        finally:
            if self._channel:
                await self._channel.close()
                self._channel = None
                self._client = None
