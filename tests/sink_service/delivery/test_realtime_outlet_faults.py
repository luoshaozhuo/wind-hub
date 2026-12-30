"""P1 outlet fault matrix: real Redis/Gateway adapters against scripted peers.

The production ``RedisOutput`` (real RESP over a real TCP socket) and
``GatewayOutput`` (real gRPC loopback with real lease renewals) face a
hand-written scripted peer that hangs, drops the connection, refuses service
or rejects the lease.  This covers the P1 fault scenarios at the outlet
boundary without a real Redis or a real G1 Gateway:

2.  Redis timeout / disconnect / connect refusal with engine-level recovery
3.  G1 gRPC timeout / transport loss: fail-closed lease semantics, no blind retry
4.  lease expiry, explicit no-confirm drop semantics and lease re-acquisition
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, Never

import grpc
import pytest

from contracts import industrial_gateway_pb2 as gateway
from contracts import industrial_gateway_pb2_grpc as gateway_rpc
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import RealtimeEngine
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.adapters.outbound.gateway import GatewayOutput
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


class FakeGateway(gateway_rpc.IndustrialGatewayServiceServicer):
    """Real grpc.aio IndustrialGateway with controllable lease/update faults."""

    def __init__(self) -> None:
        self.lease_calls: list[gateway.ClaimTargetsRequest] = []
        self.update_calls: list[gateway.UpdateVariablesRequest] = []
        self.renew_accept = True
        self.update_mode = "ok"  # ok | abort | hang | mismatch | missing
        self.hang_seconds = 0.8
        self.fail_variables: set[str] = set()

    async def _unsupported(
        self, request: object, context: grpc.aio.ServicerContext[Any, Any]
    ) -> Never:
        await context.abort(grpc.StatusCode.UNIMPLEMENTED, "unexpected Gateway RPC")
        raise AssertionError("abort returned")

    ListGateways = GetGateway = StartGateway = StopGateway = _unsupported
    ListVariables = ReadVariables = _unsupported

    async def ClaimTargets(  # noqa: N802
        self,
        request: gateway.ClaimTargetsRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> gateway.ClaimTargetsResponse:
        self.lease_calls.append(request)
        if request.action == "RENEW" and not self.renew_accept:
            return gateway.ClaimTargetsResponse(accepted=False, error_code="LEASE_EXPIRED")
        return gateway.ClaimTargetsResponse(accepted=True, lease_token="lease-1")

    async def UpdateVariables(  # noqa: N802
        self,
        request: gateway.UpdateVariablesRequest,
        context: grpc.aio.ServicerContext[Any, Any],
    ) -> gateway.UpdateVariablesResponse:
        self.update_calls.append(request)
        if self.update_mode == "abort":
            await context.abort(grpc.StatusCode.UNAVAILABLE, "gateway link down")
        if self.update_mode == "hang":
            await asyncio.sleep(self.hang_seconds)
        if self.update_mode == "missing":
            return gateway.UpdateVariablesResponse(
                results=[gateway.VariableUpdateResult(variable_id="v1", success=True)]
            )
        if self.update_mode == "mismatch":
            return gateway.UpdateVariablesResponse(
                results=[gateway.VariableUpdateResult(variable_id="ghost", success=True)]
            )
        return gateway.UpdateVariablesResponse(
            results=[
                gateway.VariableUpdateResult(
                    variable_id=update.variable_id,
                    success=update.variable_id not in self.fail_variables,
                )
                for update in request.values
            ]
        )


def _mapped(identity: str, value: float, targets: tuple[str, ...] = ("v1",)) -> DeliveryPoint:
    return replace(
        _sample(identity, value=value),
        target_values=tuple((variable, value) for variable in targets),
    )


async def _gateway_chain(
    *, lease_ms: int = 6000, targets: tuple[str, ...] = ("v1",)
) -> tuple[GatewayOutput, FakeGateway, grpc.aio.Server, int]:
    peer = FakeGateway()
    server = grpc.aio.server()
    gateway_rpc.add_IndustrialGatewayServiceServicer_to_server(peer, server)
    port = reserve_port()
    assert server.add_insecure_port(f"127.0.0.1:{port}")
    await server.start()
    output = GatewayOutput(
        endpoint=f"127.0.0.1:{port}",
        gateway_id="gw1",
        owner_id="sink-main",
        variable_ids=targets,
        timeout_ms=300,
        lease_ms=lease_ms,
        max_batch_size=10,
    )
    return output, peer, server, port


# --- Scenario 3: G1 gRPC timeout / disconnect ------------------------------


@pytest.mark.network_failure
async def test_gateway_transport_failure_fails_closed_without_blind_retry() -> None:
    output, peer, server, _port = await _gateway_chain()
    await output.open()
    try:
        peer.update_mode = "abort"  # the G1 link drops mid-flight
        outcome = await output.write_batch((_mapped("g1", value=42.0),))
        assert outcome.delivered == ()
        assert outcome.error == "GATEWAY_UPDATE_UNKNOWN"
        assert output._unhealthy is True

        # Fail closed: no blind retry of a write whose side effects are unknown.
        again = await output.write_batch((_mapped("g2", value=43.0),))
        assert again.delivered == ()
        assert again.settled == ()
        assert again.error == "GATEWAY_LEASE_UNAVAILABLE"
        assert len(peer.update_calls) == 1
    finally:
        await output.close()
        await server.stop(1)


@pytest.mark.timeout_semantics
async def test_gateway_write_timeout_marks_the_lease_unhealthy() -> None:
    output, peer, server, _port = await _gateway_chain()
    await output.open()
    try:
        peer.update_mode = "hang"  # G1 stops answering within the write timeout
        outcome = await output.write_batch((_mapped("g1", value=42.0),))
        assert outcome.delivered == ()
        assert outcome.settled == ()
        assert outcome.error == "GATEWAY_UPDATE_UNKNOWN"
        assert output._unhealthy is True
    finally:
        await output.close()
        await server.stop(1)


async def test_gateway_result_mismatch_fences_the_lease() -> None:
    output, peer, server, _port = await _gateway_chain()
    await output.open()
    try:
        peer.update_mode = "mismatch"  # replies reference variables we never sent
        outcome = await output.write_batch((_mapped("g1", value=42.0),))
        assert outcome.delivered == ()
        assert outcome.error == "GATEWAY_RESULT_MISMATCH"
        assert output._unhealthy is True
    finally:
        await output.close()
        await server.stop(1)


async def test_incomplete_gateway_receipt_fences_unknown_batch() -> None:
    targets = ("v1", "v2")
    output, peer, server, _port = await _gateway_chain(targets=targets)
    await output.open()
    try:
        peer.update_mode = "missing"
        outcome = await output.write_batch((_mapped("g1", 42.0, targets),))
        assert not outcome.delivered and not outcome.settled
        assert outcome.error == "GATEWAY_RESULT_MISMATCH"
        assert output._unhealthy
        assert len(peer.update_calls) == 1
    finally:
        await output.close()
        await server.stop(1)


async def test_gateway_partial_failure_settles_without_confirming_the_sample() -> None:
    targets = ("v1", "v2")
    output, peer, server, _port = await _gateway_chain(targets=targets)
    await output.open()
    try:
        peer.fail_variables = {"v2"}
        outcome = await output.write_batch((_mapped("g1", 42.0, targets),))
        # One variable landed, one failed: the sample is settled but never
        # confirmed as delivered, and the failure is counted.
        assert outcome.delivered == ()
        assert outcome.settled == (0,)
        assert outcome.error == "GATEWAY_PARTIAL"
        assert outcome.failed_attempts == 1
    finally:
        await output.close()
        await server.stop(1)


# --- Scenario 4: lease expiry, drop semantics and re-acquisition -----------


async def test_lease_expiry_rejects_writes_and_reacquire_rebuilds_the_outlet() -> None:
    output, peer, server, _port = await _gateway_chain(lease_ms=60)  # renew every 20 ms
    await output.open()
    try:
        confirmed = await output.write_batch((_mapped("g1", value=42.0),))
        assert confirmed.delivered == (0,)

        # The Gateway-side lease expires: renewal is rejected and the outlet
        # fails closed instead of writing with a stale fencing token.
        peer.renew_accept = False
        await _wait_until(lambda: output._unhealthy)
        assert output._lease_token == ""
        rejected = await output.write_batch((_mapped("g2", value=43.0),))
        assert rejected.delivered == ()
        assert rejected.settled == ()
        assert rejected.error == "GATEWAY_LEASE_UNAVAILABLE"
        assert len(peer.update_calls) == 1  # nothing was sent without a lease

        # Rebuild: release ownership state and re-acquire the targets.
        await output.close()
        peer.renew_accept = True
        await output.open()
        revived = await output.write_batch((_mapped("g3", value=44.0),))
        assert revived.delivered == (0,)
        acquires = [call for call in peer.lease_calls if call.action == "ACQUIRE"]
        assert len(acquires) == 2
    finally:
        await output.close()
        await server.stop(1)


async def test_lease_outage_retains_fresh_samples_and_drops_stale_with_accounting() -> None:
    """During a lease outage fresh samples are retained and retried; stale ones
    are explicitly dropped and counted — never silently lost."""

    class LeaseDownWriter:
        def __init__(self) -> None:
            self.down = True

        async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
            if self.down:
                return BatchOutcome((), (), "GATEWAY_LEASE_UNAVAILABLE")
            n = len(samples)
            return BatchOutcome(
                delivered=tuple(range(n)),
                settled=tuple(range(n)),
                successful_attempts=1,
            )

    writer = LeaseDownWriter()
    engine = RealtimeEngine(
        writer=writer,
        wind_farm_id=FARM,
        collector_id=COLLECTOR,
        devices=frozenset(),
        points=frozenset(),
        policy="periodic",
        period_ms=20,
        max_points=1000,
        max_age_ms=None,
        absolute_threshold=0.0,
        relative_threshold=0.0,
    )
    await engine.start()
    try:
        assert engine.offer(_sample("keep", point="p_keep", staleness=60_000))
        assert engine.offer(_sample("perish", point="p_perish", staleness=40))
        await _wait_until(lambda: engine.last_error == "GATEWAY_LEASE_UNAVAILABLE")
        await asyncio.sleep(0.12)  # several cycles; "perish" exceeds its 40 ms budget

        # Explicit drop semantics: only the stale sample is dropped and counted.
        assert engine.delivered_total == 0
        assert engine.dropped_total == 1
        assert ("wtg-1", "p_perish") not in engine._latest
        # The fresh sample is retained (not lost) and still being retried.
        assert ("wtg-1", "p_keep") in engine._latest

        writer.down = False  # the lease comes back
        await _wait_until(lambda: engine.delivered_total >= 1)
        confirmed = [item["sample_id"] for item in engine.confirmed_samples]
        assert confirmed == ["keep"]
    finally:
        await engine.stop()


def test_redis_bulk_headers_preserve_wire_bytes() -> None:
    from sink_service.infrastructure.adapters.outbound.realtime_adapters import _redis_command

    parts = ("测点", b"", b"\x00\r\n", b"x" * 1024, b"y" * 1025, b"z" * 8192)
    raw = [part.encode() if isinstance(part, str) else part for part in parts]
    expected = b"*6\r\n" + b"".join(b"$%d\r\n%s\r\n" % (len(item), item) for item in raw)
    assert _redis_command(*parts) == expected
