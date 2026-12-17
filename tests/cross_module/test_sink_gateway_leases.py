"""在回环 gRPC 上验证 Sink 和 Gateway 的租约、逐点结果与写事件边界。"""

from __future__ import annotations

import asyncio
import multiprocessing
from contextlib import suppress
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import NoReturn

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import industrial_gateway_pb2 as pb
from contracts import industrial_gateway_pb2_grpc as rpc
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import GatewayGrpcService
from industrial_gateway.infrastructure.observability import GatewayObservability
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.infrastructure.adapters.outbound.gateway import GatewayOutput

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


class _Forwarder:
    def capture(self, **kwargs: object) -> NoReturn:
        raise AssertionError("注入不应生成控制命令")


@pytest.mark.mock_service
@pytest.mark.asyncio
async def test_sink_lease_partial_update_and_stale_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = "test-only-sink-" + "x" * 32
    key = "WIND_HUB_GATEWAY_SINK_TOKEN"
    monkeypatch.setenv(key, token)
    caller = SimpleNamespace(caller_id="sink", token_env=key, permissions=("inject", "read"))
    security = SimpleNamespace(callers=[caller])
    settings = SimpleNamespace(
        desired_state="STOP",
        device_id="wtg",
        read_stale_after_ms=None,
        listen_host="127.0.0.1",
        listen_port=0,
        control=SimpleNamespace(enabled=True),
    )
    variables = {
        name: SimpleNamespace(data_type="float32", address={}) for name in ("power", "speed")
    }
    config = SimpleNamespace(
        service=SimpleNamespace(security=security),
        servers={"g1": SimpleNamespace(settings=settings, variables=variables)},
        revision="a" * 64,
    )
    runtime = GatewayApplicationRuntime(
        config,
        build_listener=lambda *args: None,
        build_forwarder=lambda *args: _Forwarder(),
        observability=GatewayObservability(window_seconds=60, interval_ms=1000),
    )
    server = grpc.aio.server()
    rpc.add_IndustrialGatewayServiceServicer_to_server(GatewayGrpcService(runtime), server)
    endpoint = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    output = GatewayOutput(
        endpoint=endpoint,
        gateway_id="g1",
        owner_id="sink-generation-1",
        variable_ids=("power", "speed"),
        timeout_ms=3000,
        lease_ms=10000,
        max_batch_size=10,
    )
    store = runtime.instances["g1"].store
    await server.start()
    try:
        await output.open()
        try:
            now = datetime.now(UTC)
            point = DeliveryPoint(
                wind_farm_id="farm",
                collector_id="collector",
                task_id="task",
                device_type="wind",
                device_id="wtg",
                point_table_id="table",
                batch_id="batch",
                point_id="p",
                sample_id="sample",
                value=41.5,
                quality="good",
                sample_time=now,
                publish_time=now,
                receive_time=now,
                max_staleness_ms=30000,
                target_values=(("power", 41.5),),
            )
            receipt = await output.write_batch((point,))
            assert receipt.delivered == (0,)
            assert store.read("power").value == 41.5
            request = pb.UpdateVariablesRequest(gateway_id="g1", lease_token=output._lease_token)
            request.values.add(variable_id="power").value.double_value = 42.5
            request.values.add(variable_id="speed").value.string_value = "invalid"
            metadata = (("authorization", f"Bearer {token}"),)
            async with grpc.aio.insecure_channel(endpoint) as channel:
                client = rpc.IndustrialGatewayServiceStub(channel)
                reply = await client.UpdateVariables(request, metadata=metadata, timeout=5)
                assert [(r.variable_id, r.success) for r in reply.results] == [
                    ("power", True),
                    ("speed", False),
                ]
                assert reply.results[1].error_code
                assert store.read("speed").value is None
                snapshot = store.read("power")
                assert snapshot.value == 42.5

                options = {"metadata": metadata, "timeout": 5}
                listed = await client.ListGateways(pb.ListGatewaysRequest(), **options)
                detail = await client.GetGateway(common.ObjectId(id="g1"), **options)
                assert list(listed.gateways) == [detail.gateway]
                assert detail.gateway.revision == config.revision
                page = await client.ListVariables(
                    pb.ListVariablesRequest(gateway_id="g1", page_size=1), **options
                )
                assert [v.variable_id for v in page.variables] == ["power"]
                assert page.next_page_token
                tail = await client.ListVariables(
                    pb.ListVariablesRequest(gateway_id="g1", page_token=page.next_page_token),
                    **options,
                )
                assert [v.variable_id for v in tail.variables] == ["speed"]
                assert not tail.next_page_token
                operation = common.OperationRequest(id="g1", expected_revision=config.revision)
                for method, command in (
                    (client.StartGateway, operation),
                    (client.StopGateway, operation),
                    (client.ExecuteSimulationCommand, pb.SimulationCommandRequest(gateway_id="g1")),
                    (
                        client.GetSimulationExecutionResult,
                        pb.SimulationExecutionQuery(gateway_id="g1"),
                    ),
                ):
                    with pytest.raises(grpc.aio.AioRpcError) as denied:
                        await method(command, **options)
                    assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
                unchanged = await client.GetGateway(common.ObjectId(id="g1"), **options)
                assert unchanged == detail
                assert store.read("power") == snapshot and not runtime.write_events

                # 多点更新允许部分成功。并发读只校验同一变量的版本与时间戳。
                query = pb.ReadVariablesRequest(gateway_id="g1", variable_ids=["power", "power"])
                first_read = asyncio.Event()
                first_write = asyncio.Event()
                observed = asyncio.Event()

                async def writer() -> None:
                    await first_read.wait()
                    for number in range(1, 25):
                        update = pb.UpdateVariablesRequest(
                            gateway_id="g1", lease_token=output._lease_token
                        )
                        update.values.add(variable_id="power").value.double_value = 42.5 + number
                        ack = await client.UpdateVariables(update, metadata=metadata, timeout=5)
                        assert ack.results[0].success
                        if number == 1:
                            first_write.set()
                            await observed.wait()

                async def reader() -> None:
                    previous = 42.5
                    while True:
                        page = await client.ReadVariables(query, metadata=metadata, timeout=5)
                        left, right = page.values
                        assert left == right and left.quality == "GOOD"
                        assert left.HasField("sample_timestamp")
                        value = left.value.double_value
                        assert previous <= value <= 66.5 and (value - 42.5).is_integer()
                        if not first_read.is_set():
                            assert value == 42.5
                            first_read.set()
                            await first_write.wait()
                        elif not observed.is_set():
                            assert value == 43.5
                            observed.set()
                        if value == 66.5:
                            return
                        previous = value

                async with asyncio.timeout(8), asyncio.TaskGroup() as group:
                    group.create_task(writer())
                    group.create_task(reader())
                snapshot = store.read("power")
                assert snapshot.value == 66.5
        finally:
            await output.close()
        async with grpc.aio.insecure_channel(endpoint) as channel:
            client = rpc.IndustrialGatewayServiceStub(channel)
            with pytest.raises(grpc.aio.AioRpcError) as stale:
                await client.UpdateVariables(request, metadata=metadata, timeout=5)
            assert stale.value.code() == grpc.StatusCode.FAILED_PRECONDITION
        assert store.read("power") == snapshot
        assert not runtime.write_events
    finally:
        await server.stop(0)


def _gateway_child(pipe, token_env: str, revision: str) -> None:
    """只在独立子进程的回环地址上启动真实 Gateway 和 Modbus 监听器。"""
    from tests.industrial_gateway.lifecycle.test_reload_diagnostics import _listener, _view
    from tests.support.process import free_port

    async def run() -> None:
        caller = SimpleNamespace(
            caller_id="sink", token_env=token_env, permissions=("inject", "read")
        )
        service = SimpleNamespace(
            security=SimpleNamespace(callers=[caller]), grpc=None, metrics=None
        )
        view = _view(free_port())
        view.variables["power"].address = {}
        view.settings.desired_state = "START"
        view.settings.read_stale_after_ms = None
        view.settings.listen_host = "127.0.0.1"
        runtime = GatewayApplicationRuntime(
            SimpleNamespace(service=service, servers={"g1": view}, revision=revision),
            build_listener=_listener,
            build_forwarder=lambda *args: pytest.fail("unexpected command forwarding"),
            observability=GatewayObservability(window_seconds=60, interval_ms=1000),
        )
        service_rpc = grpc.aio.server()
        rpc.add_IndustrialGatewayServiceServicer_to_server(GatewayGrpcService(runtime), service_rpc)
        port = service_rpc.add_insecure_port("127.0.0.1:0")
        try:
            await runtime.start()
            await service_rpc.start()
            instance = runtime.instances["g1"]
            assert instance.protocol_server.is_serving
            pipe.send((port, view.settings.listen_port))
            while True:
                if not pipe.poll():
                    await asyncio.sleep(0.02)
                    continue
                action = pipe.recv()
                if action == "stop":
                    break
                assert action == "interrupt"
                await instance.protocol_server.stop()
                assert not instance.protocol_server.is_serving
                async with asyncio.timeout(12):
                    while not instance.protocol_server.is_serving:
                        await asyncio.sleep(0.05)
                pipe.send(instance.lifecycle.status.restart_count)
            assert not runtime.write_events
        finally:
            await service_rpc.stop(0)
            await runtime.stop()
            pipe.close()

    asyncio.run(run())


@pytest.mark.real_service
@pytest.mark.asyncio
async def test_independent_g1_watchdog_and_previous_process_lease(monkeypatch) -> None:
    """两个隔离 G1 代际，正式 Sink 注入后以独立 Modbus 客户端读回。"""
    from uuid import uuid4

    from pymodbus.client import AsyncModbusTcpClient

    key = "WIND_HUB_GATEWAY_SINK_TOKEN"
    token = uuid4().hex + uuid4().hex
    monkeypatch.setenv(key, token)
    context = multiprocessing.get_context("spawn")
    stale = None
    for version, value in (("a", 41), ("b", 52)):
        parent, child = context.Pipe()
        process = context.Process(target=_gateway_child, args=(child, key, version * 64))
        process.start()
        child.close()
        try:
            assert await asyncio.to_thread(parent.poll, 20)
            port, listener = parent.recv()
            endpoint = f"127.0.0.1:{port}"
            output = GatewayOutput(
                endpoint=endpoint,
                gateway_id="g1",
                owner_id=f"sink-{version}",
                variable_ids=("power",),
                timeout_ms=3000,
                lease_ms=60000,
                max_batch_size=10,
            )
            await output.open()
            try:
                if stale is not None:
                    async with grpc.aio.insecure_channel(endpoint) as channel:
                        rpc_client = rpc.IndustrialGatewayServiceStub(channel)
                        with pytest.raises(grpc.aio.AioRpcError) as denied:
                            await rpc_client.UpdateVariables(
                                stale,
                                metadata=(("authorization", f"Bearer {token}"),),
                                timeout=5,
                            )
                        assert denied.value.code() == grpc.StatusCode.FAILED_PRECONDITION
                now = datetime.now(UTC)
                point = DeliveryPoint(
                    wind_farm_id="farm",
                    collector_id="col",
                    task_id="task",
                    device_type="wind",
                    device_id="wtg",
                    point_table_id="table",
                    batch_id=version,
                    point_id="p",
                    sample_id=version,
                    value=value,
                    quality="good",
                    sample_time=now,
                    publish_time=now,
                    receive_time=now,
                    max_staleness_ms=30000,
                    target_values=(("power", value),),
                )
                assert (await output.write_batch((point,))).delivered == (0,)
                stale = pb.UpdateVariablesRequest(gateway_id="g1", lease_token=output._lease_token)
                stale.values.add(variable_id="power").value.uint64_value = 99
                for restart in (False, True):
                    if restart:
                        parent.send("interrupt")
                        assert await asyncio.to_thread(parent.poll, 15)
                        assert parent.recv() >= 1
                    client = AsyncModbusTcpClient("127.0.0.1", port=listener, timeout=3)
                    try:
                        assert await client.connect()
                        result = await client.read_holding_registers(0, count=1, device_id=7)
                        assert not result.isError() and result.registers == [value]
                    finally:
                        client.close()
            finally:
                await output.close()
        finally:
            if process.is_alive():
                with suppress(BrokenPipeError):
                    parent.send("stop")
            parent.close()
            await asyncio.to_thread(process.join, 10)
            if process.is_alive():
                process.kill()
                process.join()
            assert process.exitcode == 0


@pytest.mark.real_service
async def test_generator_ack_and_independent_modbus_observation(monkeypatch):
    from uuid import uuid4

    from pymodbus.client import AsyncModbusTcpClient

    from data_generator.domain.model import DataBatch, DataPoint, OutputMapping, OutputTarget
    from data_generator.domain.scenario import Scenario
    from data_generator.infrastructure.adapters.outbound.gateway import GatewayWriter

    key = "WIND_HUB_TEST_DG_G1"
    monkeypatch.setenv(key, uuid4().hex + uuid4().hex)
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    process = context.Process(target=_gateway_child, args=(child, key, "d" * 64))
    process.start()
    child.close()
    try:
        assert await asyncio.to_thread(parent.poll, 20)
        port, listener = parent.recv()
        scenario = Scenario(
            scenario_id="dg-proof",
            version="1",
            description="independent G1 observation",
            source={},
            devices=("wtg",),
            points={("wtg", "power"): {"data_type": "uint16"}},
            mappings=(OutputMapping("wtg", "power", OutputTarget("g1", "power")),),
            gateways={"g1": f"127.0.0.1:{port}"},
        )
        writer = GatewayWriter(timeout=3, gateway_token_env=key)
        observer = AsyncModbusTcpClient("127.0.0.1", port=listener, timeout=3)
        accepted, observed = [], []
        try:
            await writer.validate(scenario)
            await writer.claim(scenario, "owner")
            assert await observer.connect()
            for seq in (1, 2, 3):
                now = datetime.now(UTC)
                point = DataPoint("wtg", "power", 100 + seq, now)
                batch = DataBatch("owner", seq, now, (point,))
                (ack,) = await writer.send(scenario, batch)
                assert ack.state == "SUCCESS"
                accepted.append(seq)
                assert seq not in observed
                result = await observer.read_holding_registers(0, count=1, device_id=7)
                assert not result.isError() and len(result.registers) == 1
                observed.append(result.registers[0] - 100)
                assert observed == accepted
            assert accepted == observed == [1, 2, 3]
            assert await writer.release(scenario, "owner")
        finally:
            observer.close()
            assert await writer.close()
    finally:
        if process.is_alive():
            with suppress(BrokenPipeError):
                parent.send("stop")
        parent.close()
        await asyncio.to_thread(process.join, 10)
        if process.is_alive():
            process.kill()
            await asyncio.to_thread(process.join)
        assert process.exitcode == 0
