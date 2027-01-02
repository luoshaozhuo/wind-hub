"""真实 RESP 套接字验证超时、断线、拒绝连接和恢复。"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime

import pytest

from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import RealtimeEngine
from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisOutput
from sink_service.infrastructure.realtime_runtime import _SerializedTarget
from tests.support.gateway import reserve_port

pytestmark = [
    pytest.mark.module,
    pytest.mark.reliability,
    pytest.mark.fault_injection,
    pytest.mark.mock_service,
]

FARM = "farm-a"
COLLECTOR = "collector-1"


def _sample(
    sample_id: str,
    *,
    value: float = 1.0,
    device: str = "wtg-1",
    point: str = "p1",
    staleness: int | None = 60_000,
) -> DeliveryPoint:
    now = datetime.now(UTC)
    return DeliveryPoint(
        wind_farm_id=FARM,
        collector_id=COLLECTOR,
        task_id="task-1",
        device_type="turbine",
        device_id=device,
        point_table_id="pt-1",
        batch_id="batch-1",
        point_id=point,
        sample_id=sample_id,
        value=value,
        quality="good",
        sample_time=now,
        publish_time=now,
        receive_time=now,
        max_staleness_ms=staleness,
    )


async def _wait_until(condition: object, *, timeout: float = 2.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not bool(condition()):  # type: ignore[operator]
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError("timed out waiting for outlet state")
        await asyncio.sleep(0.005)


# --- Scripted Redis RESP peer (real TCP, hand-written server) ---------------


class RespPeer:
    """A scripted Redis peer: ``hang`` keeps the socket silent, ``drop`` closes
    it after the request, ``ok`` answers the batch EVAL like Redis would."""

    def __init__(self, mode: str = "ok") -> None:
        self.mode = mode
        self.requests: list[str] = []
        self._release = asyncio.Event()
        self._server: asyncio.Server | None = None

    async def start(self, port: int) -> None:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", port)

    async def close(self) -> None:
        self._release.set()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            request = await self._read_command(reader)
            assert request[0] == "SET"
            writer.write(b"+OK\r\n")
            await writer.drain()
            request = await self._read_command(reader)
            self.requests.append(" ".join(request))
            if self.mode == "hang":
                await self._release.wait()
                return  # never replied
            if self.mode == "drop":
                return  # closing the socket is the failure signal
            key_count = int(request[2]) - 1  # 排除会话键，每个样本含测量键和质量水位键。
            assert key_count % 2 == 0
            count = key_count // 2
            writer.write(b"*%d\r\n" % count + b":1\r\n" * count)
            await writer.drain()
        except (asyncio.IncompleteReadError, AssertionError, ValueError):
            return
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    @staticmethod
    async def _read_command(reader: asyncio.StreamReader) -> list[str]:
        header = await reader.readline()
        assert header.startswith(b"*")
        parts: list[str] = []
        for _ in range(int(header[1:-2])):
            length = await reader.readline()
            assert length.startswith(b"$")
            payload = await reader.readexactly(int(length[1:-2]) + 2)
            parts.append(payload[:-2].decode("utf-8"))
        return parts


# --- Scenario 2: Redis output timeout / disconnect / refusal ---------------


@pytest.mark.network_failure
async def test_redis_write_timeout_settles_nothing_then_recovers_on_reconnect() -> None:
    port = reserve_port()
    peer = RespPeer(mode="hang")
    await peer.start(port)
    writer = RedisOutput(host="127.0.0.1", port=port, namespace="rt:fault", timeout_ms=100)
    await writer.open()
    try:
        outcome = await writer.write_batch((_sample("t1"),))
        # A timed-out script may have executed: nothing is ever confirmed.
        assert outcome.delivered == ()
        assert outcome.settled == ()
        assert outcome.successful_attempts == 0

        # The dead session is torn down and the next write reconnects.
        peer.mode = "ok"
        recovered = await writer.write_batch((_sample("t2"),))
        assert recovered.delivered == (0,)
        assert recovered.settled == (0,)
        assert len(peer.requests) == 2
    finally:
        await peer.close()
        await writer.close()


@pytest.mark.network_failure
async def test_redis_dropped_connection_returns_error_outcome_and_recovers() -> None:
    port = reserve_port()
    peer = RespPeer(mode="drop")
    await peer.start(port)
    writer = RedisOutput(host="127.0.0.1", port=port, namespace="rt:fault", timeout_ms=100)
    await writer.open()
    try:
        outcome = await writer.write_batch((_sample("d1"),))
        assert outcome.delivered == ()
        assert outcome.settled == ()
        assert outcome.error != ""  # a dropped session is loud evidence

        peer.mode = "ok"
        recovered = await writer.write_batch((_sample("d2"),))
        assert recovered.delivered == (0,)
    finally:
        await peer.close()
        await writer.close()


@pytest.mark.network_failure
async def test_redis_connect_refusal_is_retried_until_the_endpoint_returns() -> None:
    """Engine + real RedisOutput: a refused connection never kills the loop."""
    port = reserve_port()  # nothing is listening on this port yet
    target = _SerializedTarget(
        RedisOutput(host="127.0.0.1", port=port, namespace="rt:fault", timeout_ms=100),
        timeout_ms=100,
    )
    engine = RealtimeEngine(
        writer=target,
        wind_farm_id=FARM,
        collector_id=COLLECTOR,
        devices=frozenset(),
        points=frozenset(),
        policy="periodic",
        period_ms=30,
        max_points=1000,
        max_age_ms=None,
        absolute_threshold=0.0,
        relative_threshold=0.0,
    )
    peer = RespPeer(mode="ok")
    await engine.start()
    try:
        assert engine.offer(_sample("refused-1"))
        await _wait_until(lambda: engine.last_error != "")
        assert engine.running is True  # the scheduler survives the refusal
        assert engine.delivered_total == 0

        await peer.start(port)  # the Redis endpoint comes back
        await _wait_until(lambda: engine.delivered_total >= 1, timeout=3.0)
        assert engine.confirmed_samples[0]["sample_id"] == "refused-1"
    finally:
        await engine.stop()
        await peer.close()
        await target.close()


# --- Scripted G1 Gateway peer (real gRPC loopback) --------------------------
