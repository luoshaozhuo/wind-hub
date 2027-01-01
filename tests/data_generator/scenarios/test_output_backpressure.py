"""UC-03 组件级：在途容量、Gateway 串行、UNKNOWN 隔离与背压。

无法用真实 Gateway 稳定制造挂起/超时，故故障注入器实现**冻结的正式
IndustrialGatewayService 契约**（与生产同一份 proto，不引入旧接口），
仅用于组件层背压/超时语义；成功路径由 integration/system 层真实 Gateway 证明。
"""

from __future__ import annotations

import asyncio

import grpc
import pytest

from contracts import industrial_gateway_pb2 as gw
from contracts import industrial_gateway_pb2_grpc as gw_rpc
from contracts.scalar_codec import decode_scalar
from data_generator.domain.model import DataBatch, DataPoint, OutputTarget
from data_generator.domain.scenario import Scenario
from data_generator.infrastructure.adapters.outbound.gateway import GatewayWriter
from industrial_gateway.application.variable_leases import ClaimRequest, LeaseError, VariableLeases
from industrial_gateway.application.variable_store import VariableStore

pytestmark = [
    pytest.mark.module,
    pytest.mark.performance,
    pytest.mark.overload,
    pytest.mark.mock_service,
]


@pytest.fixture(autouse=True)
def _gateway_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """GatewayWriter 运行期要求可打印令牌；本文件测背压语义，不测鉴权拒绝。"""
    monkeypatch.setenv("WIND_HUB_TEST_DG_GATEWAY_TOKEN", "test-only-gateway-token-0123456789")


class FaultGatewayService(gw_rpc.IndustrialGatewayServiceServicer):
    def __init__(
        self,
        *,
        delay: float = 0.0,
        gate: asyncio.Event | None = None,
        per_item_fail: frozenset[str] = frozenset(),
        omit: frozenset[str] = frozenset(),
        abort: grpc.StatusCode | None = None,
    ) -> None:
        self.delay = delay
        self.gate = gate
        self.per_item_fail = per_item_fail
        self.omit = omit
        self.abort = abort
        self.calls: list[list[str]] = []
        # 复用生产 VariableLeases 权威；Fake 通道无 mTLS 对端身份，
        # 全部调用方共享同一测试主体。
        self.leases = VariableLeases()
        self.store = VariableStore({"GW01.a": "float32", "GW01.b": "float32"})
        self._principal = "fault-gateway-test"
        self._writable = frozenset({"GW01.a", "GW01.b"})

    async def GetGateway(self, request, context):  # noqa: ANN001, ANN202, N802
        await context.abort(grpc.StatusCode.UNIMPLEMENTED, "not used by data generator")

    async def StartGateway(self, request, context):  # noqa: ANN001, ANN202, N802
        await context.abort(grpc.StatusCode.UNIMPLEMENTED, "not used by data generator")

    async def StopGateway(self, request, context):  # noqa: ANN001, ANN202, N802
        await context.abort(grpc.StatusCode.UNIMPLEMENTED, "not used by data generator")

    async def ListGateways(self, request, context):  # noqa: ANN001, ANN202, N802
        return gw.ListGatewaysResponse(
            gateways=[gw.Gateway(gateway_id="gw-a", actual_state="RUNNING")]
        )

    async def ClaimTargets(self, request, context):  # noqa: ANN001, ANN202, N802
        ids = list(request.variable_ids)
        result = await self.leases.claim(
            ClaimRequest(
                gateway_id=request.gateway_id,
                owner_id=request.owner_id,
                principal=self._principal,
                variable_ids=tuple(ids),
                action=request.action,
                lease_token=request.lease_token,
                lease_ms=request.lease_ms,
            ),
            self._writable,
        )
        return gw.ClaimTargetsResponse(
            accepted=result.accepted,
            lease_token=result.lease_token,
            error_code=result.error_code,
        )

    async def ListVariables(self, request, context):  # noqa: ANN001, N802
        return gw.ListVariablesResponse(
            variables=[
                gw.Variable(
                    variable_id="GW01.a", name="GW01.a", data_type="float32", writable=True
                ),
                gw.Variable(
                    variable_id="GW01.b", name="GW01.b", data_type="float32", writable=True
                ),
            ]
        )

    async def UpdateVariables(self, request, context):  # noqa: ANN001, N802
        ids = [item.variable_id for item in request.values]
        try:
            await self.leases.update(
                request.gateway_id,
                self.store,
                [(item.variable_id, decode_scalar(item.value)) for item in request.values],
                request.lease_token,
                self._principal,
            )
        except LeaseError:
            await context.abort(grpc.StatusCode.FAILED_PRECONDITION, "LEASE_LOST")
        except ValueError:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "duplicate variable_id")
        self.calls.append(ids)
        if self.abort is not None:
            await context.abort(self.abort, "injected")
        if self.gate is not None:
            await self.gate.wait()
        if self.delay:
            await asyncio.sleep(self.delay)
        results = [
            gw.VariableUpdateResult(
                variable_id=item.variable_id,
                success=item.variable_id not in self.per_item_fail,
                error_code="INJECTED" if item.variable_id in self.per_item_fail else "",
            )
            for item in request.values
            if item.variable_id not in self.omit
        ]
        return gw.UpdateVariablesResponse(results=results)

    async def ReadVariables(self, request, context):  # noqa: ANN001, ANN202, N802
        await context.abort(grpc.StatusCode.UNIMPLEMENTED, "not used by data generator")


def _scenario(bind: str) -> Scenario:
    from data_generator.domain.model import OutputMapping

    return Scenario(
        scenario_id="s",
        version="1.0.0",
        description="",
        source={"kind": "simulation", "interval_seconds": 1.0, "seed": 1},
        devices=("GW01",),
        points={
            ("GW01", "a"): {"data_type": "float32"},
            ("GW01", "b"): {"data_type": "float32"},
        },
        mappings=(
            OutputMapping("GW01", "a", OutputTarget("g1", "GW01.a")),
            OutputMapping("GW01", "b", OutputTarget("g1", "GW01.b")),
        ),
        gateways={"g1": bind},
    )


def _batch() -> DataBatch:
    from datetime import UTC, datetime

    now = datetime(2026, 1, 1, tzinfo=UTC)
    return DataBatch(
        "gen-1",
        1,
        now,
        (DataPoint("GW01", "a", 1.0, now), DataPoint("GW01", "b", 2.0, now)),
    )


async def _start_service(
    service: gw_rpc.IndustrialGatewayServiceServicer,
) -> tuple[grpc.aio.Server, str]:
    server = grpc.aio.server()
    gw_rpc.add_IndustrialGatewayServiceServicer_to_server(service, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    return server, f"127.0.0.1:{port}"


async def test_logical_timeout_is_unknown_and_quarantines_gateway() -> None:
    server, bind = await _start_service(FaultGatewayService(delay=2.0))
    writer = GatewayWriter(
        timeout=0.3, max_inflight=4, gateway_token_env="WIND_HUB_TEST_DG_GATEWAY_TOKEN"
    )
    try:
        scenario = _scenario(bind)
        await writer.validate(scenario)
        await writer.claim(scenario, "gen-1")
        results = await writer.send(scenario, _batch())
        assert {result.state for result in results} == {"UNKNOWN"}
        assert all(result.error_code == "RPC_TIMEOUT" for result in results)
        assert "g1" in writer.unsafe_gateways
        # 隔离后不得盲目重发：直接返回 TARGET_QUARANTINED。
        results_again = await writer.send(scenario, _batch())
        assert {result.error_code for result in results_again} == {"TARGET_QUARANTINED"}
    finally:
        await writer.release(scenario, "gen-1")
        await server.stop(grace=0)
        await writer.close()


async def test_clear_rejection_is_failed_without_quarantine() -> None:
    server, bind = await _start_service(
        FaultGatewayService(abort=grpc.StatusCode.PERMISSION_DENIED)
    )
    writer = GatewayWriter(
        timeout=1.0, max_inflight=4, gateway_token_env="WIND_HUB_TEST_DG_GATEWAY_TOKEN"
    )
    try:
        scenario = _scenario(bind)
        await writer.validate(scenario)
        await writer.claim(scenario, "gen-1")
        results = await writer.send(scenario, _batch())
        assert {result.state for result in results} == {"FAILED"}
        assert "g1" not in writer.unsafe_gateways
    finally:
        await writer.release(scenario, "gen-1")
        await server.stop(grace=0)
        await writer.close()


async def test_per_item_failure_and_missing_ack_classification() -> None:
    server, bind = await _start_service(FaultGatewayService(per_item_fail=frozenset({"GW01.b"})))
    writer = GatewayWriter(
        timeout=1.0, max_inflight=4, gateway_token_env="WIND_HUB_TEST_DG_GATEWAY_TOKEN"
    )
    try:
        scenario = _scenario(bind)
        await writer.validate(scenario)
        await writer.claim(scenario, "gen-1")
        results = await writer.send(scenario, _batch())
        states = {result.target.variable_id: result.state for result in results}
        assert states == {"GW01.a": "SUCCESS", "GW01.b": "FAILED"}
    finally:
        await writer.release(scenario, "gen-1")
        await server.stop(grace=0)
        await writer.close()

    server, bind = await _start_service(FaultGatewayService(omit=frozenset({"GW01.b"})))
    writer = GatewayWriter(
        timeout=1.0, max_inflight=4, gateway_token_env="WIND_HUB_TEST_DG_GATEWAY_TOKEN"
    )
    try:
        scenario = _scenario(bind)
        await writer.validate(scenario)
        await writer.claim(scenario, "gen-1")
        results = await writer.send(scenario, _batch())
        # 缺 ACK 属于不可信应答：整批保守标记 UNKNOWN/INVALID_ACK，并隔离 Gateway。
        assert {result.state for result in results} == {"UNKNOWN"}
        assert all(result.error_code == "INVALID_ACK" for result in results)
        assert "g1" in writer.unsafe_gateways
    finally:
        await writer.release(scenario, "gen-1")
        await server.stop(grace=0)
        await writer.close()


async def test_gateway_inflight_saturation_is_local() -> None:
    gate_a = asyncio.Event()
    service_b = FaultGatewayService()
    server_a, bind_a = await _start_service(FaultGatewayService(gate=gate_a))
    server_b, bind_b = await _start_service(service_b)
    # 阻塞 g1 到逻辑超时，g2 仍须独立完成且能继续接收下一批。
    writer = GatewayWriter(
        timeout=0.3, max_inflight=1, gateway_token_env="WIND_HUB_TEST_DG_GATEWAY_TOKEN"
    )
    from data_generator.domain.model import OutputMapping

    scenario = Scenario(
        scenario_id="s",
        version="1.0.0",
        description="",
        source={"kind": "simulation", "interval_seconds": 1.0, "seed": 1},
        devices=("GW01",),
        points={
            ("GW01", "a"): {"data_type": "float32"},
            ("GW01", "b"): {"data_type": "float32"},
        },
        mappings=(
            OutputMapping("GW01", "a", OutputTarget("g1", "GW01.a")),
            OutputMapping("GW01", "b", OutputTarget("g2", "GW01.b")),
        ),
        gateways={"g1": bind_a, "g2": bind_b},
    )
    try:
        await writer.validate(scenario)
        await writer.claim(scenario, "gen-1")
        first = await writer.send(scenario, _batch())
        assert [(r.target.gateway_id, r.state, r.error_code) for r in first] == [
            ("g1", "UNKNOWN", "RPC_TIMEOUT"),
            ("g2", "SUCCESS", ""),
        ]
        assert writer.unsettled_gateways == {"g1"}
        second = await writer.send(scenario, _batch())
        assert [r.state for r in second] == ["FAILED", "SUCCESS"]
        assert second[0].error_code == "TARGET_QUARANTINED"
        assert service_b.calls == [["GW01.b"], ["GW01.b"]]
    finally:
        gate_a.set()
        await writer.drain()
        await writer.release(scenario, "gen-1")
        await server_a.stop(grace=0)
        await server_b.stop(grace=0)
        await writer.close()


async def test_disjoint_generation_claims_share_gateway_without_token_overwrite() -> None:
    """Distinct targets on one Gateway retain separate lease tokens and release fences."""
    from datetime import UTC, datetime

    from data_generator.domain.model import OutputMapping

    server, bind = await _start_service(FaultGatewayService())
    writer = GatewayWriter(
        timeout=1.0, max_inflight=2, gateway_token_env="WIND_HUB_TEST_DG_GATEWAY_TOKEN"
    )

    def scenario(name: str, device: str, variable: str) -> Scenario:
        return Scenario(
            scenario_id=name,
            version="1",
            description="",
            source={"kind": "simulation", "interval_seconds": 1.0},
            devices=(device,),
            points={(device, "p"): {"data_type": "float32"}},
            mappings=(OutputMapping(device, "p", OutputTarget("gw-a", variable)),),
            gateways={"gw-a": bind},
        )

    first = scenario("first", "device-a", "GW01.a")
    second = scenario("second", "device-b", "GW01.b")
    now = datetime(2026, 1, 1, tzinfo=UTC)

    def batch(owner: str, device: str) -> DataBatch:
        return DataBatch(owner, 1, now, (DataPoint(device, "p", 1.0, now),))

    try:
        await writer.validate(first)
        await writer.validate(second)
        await writer.claim(first, "generation-a")
        await writer.claim(second, "generation-b")
        assert writer.has_claims("generation-a")
        assert writer.has_claims("generation-b")
        foreign = await writer.send(first, batch("generation-b", "device-a"))
        assert [item.error_code for item in foreign] == ["LEASE_NOT_HELD"]
        results_a = await writer.send(first, batch("generation-a", "device-a"))
        results_b = await writer.send(second, batch("generation-b", "device-b"))
        assert [item.state for item in results_a] == ["SUCCESS"]
        assert [item.state for item in results_b] == ["SUCCESS"]
        assert await writer.release(first, "generation-a")
        assert not writer.has_claims("generation-a")
        assert writer.has_claims("generation-b")
        again = await writer.send(second, batch("generation-b", "device-b"))
        assert [item.state for item in again] == ["SUCCESS"]
    finally:
        await writer.release(first, "generation-a")
        await writer.release(second, "generation-b")
        await server.stop(grace=0)
        await writer.close()


async def test_repeated_delivery_checks_every_reply_before_reusing_success() -> None:
    """同一映射连续发送，失败、恢复及缺项均以本次真实回执为准。"""
    service = FaultGatewayService()
    server, bind = await _start_service(service)
    writer = GatewayWriter(gateway_token_env="WIND_HUB_TEST_DG_GATEWAY_TOKEN")
    scenario = _scenario(bind)
    try:
        await writer.claim(scenario, "gen-1")
        first = await writer.send(scenario, _batch())
        second = await writer.send(scenario, _batch())
        assert len(first) == len(second) == 2
        assert all(a is b for a, b in zip(first, second, strict=True))
        service.per_item_fail = frozenset({"GW01.b"})
        failed = await writer.send(scenario, _batch())
        assert [item.state for item in failed] == ["SUCCESS", "FAILED"]
        assert failed[1].error_code == "INJECTED"
        service.per_item_fail = frozenset()
        assert await writer.send(scenario, _batch()) == first
        service.omit = frozenset({"GW01.a"})
        invalid = await writer.send(scenario, _batch())
        assert len(service.calls) == 5
        assert service.store.read("GW01.a").version == 5
        assert [item.state for item in invalid] == ["UNKNOWN", "UNKNOWN"]
        assert all(item.error_code == "INVALID_ACK" for item in invalid)
        assert "g1" in writer.unsafe_gateways
    finally:
        await writer.release(scenario, "gen-1")
        await server.stop(grace=0)
        await writer.close()


@pytest.mark.asyncio
async def test_distinct_gateways_share_endpoint_and_preserve_result_order():
    from dataclasses import replace
    from unittest.mock import Mock

    from data_generator.application.output_coordinator import GatewayOutputCoordinator
    from data_generator.application.ports.gateway_rpc import GatewayVariableResult
    from data_generator.domain.model import OutputMapping

    visited: list[str] = []
    serialized: list[str] = []
    busy: set[str] = set()
    ready = asyncio.Event()

    async def update(endpoint, gateway, token, values, timeout):
        assert gateway not in busy
        busy.add(gateway)
        visited.append(gateway)
        # gRPC aio 在下一轮事件循环中开始序列化。首个请求不应等全场构造完毕。
        asyncio.get_running_loop().call_soon(serialized.append, gateway)
        if len(visited) == len(devices):
            assert serialized and serialized[0] == visited[0]
        if len(busy) == len(devices):
            ready.set()
        await asyncio.wait_for(ready.wait(), timeout=1)
        busy.remove(gateway)
        return tuple(GatewayVariableResult(k, True, "", "") for k, _ in values)

    rpc = Mock(update=update)
    writer = GatewayOutputCoordinator(rpc, max_inflight=1)
    devices = ("a", "b", "c", "d")
    base = _batch()
    mappings = tuple(OutputMapping(d, "p", OutputTarget(d, "power")) for d in devices)
    scenario = replace(
        _scenario("localhost"),
        devices=devices,
        mappings=mappings,
        gateways={d: "localhost" for d in devices},
        points={(d, "p"): {"data_type": "float32"} for d in devices},
    )
    for d in devices:
        writer._claims[d, base.source_id] = ("localhost", "lease", ("power",), "")
    for updated, expected in [(frozenset({"b", "d"}), "bdac"), (frozenset(), "abcd")]:
        batch = replace(
            base,
            points=tuple(DataPoint(d, "p", 1.0, base.produced_at) for d in devices),
            updated_devices=updated,
        )
        visited.clear()
        serialized.clear()
        ready.clear()
        results = await writer.send(scenario, batch)
        assert "".join(visited) == expected
        assert [r.target for r in results] == [m.target for m in mappings]
        assert all(r.state == "SUCCESS" for r in results)


async def test_same_gateway_wait_is_bounded_and_does_not_leak_permits() -> None:
    """同目标超时和取消不发送，解除阻塞后仍可有序交付。"""
    service = FaultGatewayService()
    server, bind = await _start_service(service)
    writer = GatewayWriter(
        timeout=0.3, max_inflight=1, gateway_token_env="WIND_HUB_TEST_DG_GATEWAY_TOKEN"
    )
    scenario = _scenario(bind)
    try:
        await writer.validate(scenario)
        await writer.claim(scenario, "gen-1")
        async with writer._locks["g1"]:
            results = await asyncio.wait_for(writer.send(scenario, _batch()), timeout=2)
            assert {item.error_code for item in results} == {"BACKPRESSURE_TIMEOUT"}
            cancelled = asyncio.create_task(writer.send(scenario, _batch()))
            await asyncio.sleep(0)
            cancelled.cancel()
            with pytest.raises(asyncio.CancelledError):
                await cancelled
            assert not service.calls
        results = await writer.send(scenario, _batch())
        assert {item.state for item in results} == {"SUCCESS"}
        assert len(service.calls) == 1
    finally:
        await writer.release(scenario, "gen-1")
        await server.stop(grace=0)
        await writer.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("reject", [False, True])
async def test_catalog_workers_are_bounded_and_drained(reject: bool) -> None:
    from dataclasses import replace
    from unittest.mock import Mock

    from data_generator.application.output_coordinator import GatewayOutputCoordinator
    from data_generator.application.ports.gateway_rpc import (
        GatewayCallError,
        GatewayVariable,
        VariablePage,
    )
    from data_generator.domain.model import GeneratorError, OutputMapping

    active = peak = 0
    seen: set[str] = set()

    async def listing(endpoint: str, gateway: str, token: str, timeout: float) -> VariablePage:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            if reject:
                if gateway == "g0":
                    await asyncio.sleep(0)
                    raise GatewayCallError("PERMISSION_DENIED")
                await asyncio.Event().wait()
            await asyncio.sleep(0)
            if not token:
                return VariablePage((), "p2")
            assert token == "p2" and gateway not in seen
            seen.add(gateway)
            return VariablePage((GatewayVariable("a", "float32", True),), "")
        finally:
            active -= 1

    rpc = Mock(list_variables=listing)
    gateways = {f"g{i}": "localhost:50001" for i in range(300)}
    scenario = replace(
        _scenario("localhost:50001"),
        gateways=gateways,
        mappings=tuple(OutputMapping("GW01", "a", OutputTarget(g, "a")) for g in gateways),
    )
    writer = GatewayOutputCoordinator(rpc)
    if reject:
        with pytest.raises(GeneratorError, match="PERMISSION_DENIED"):
            await writer.validate(scenario)
    else:
        await writer.validate(scenario)
        assert seen == set(gateways)
    assert 0 < peak <= 8
    assert not active
    rpc.claim.assert_not_called()
