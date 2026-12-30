"""F-08 隔离软件链。物理步在 Commander 崩溃恢复后才完成。"""

from __future__ import annotations

import asyncio
import multiprocessing
import signal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import grpc
import pytest

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts import industrial_gateway_pb2_grpc as gateway_rpc
from data_generator.application.runtime import Runtime
from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.domain.model import OutputMapping, OutputTarget
from data_generator.domain.scenario import Scenario
from data_generator.infrastructure.adapters.inbound.server import DataGeneratorService
from data_generator.infrastructure.adapters.outbound.csv_history import CsvHistoryReader
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.infrastructure.adapters.inbound.grpc.data_server import GatewayGrpcService
from industrial_gateway.infrastructure.observability import GatewayObservability
from tests.commander.execution.test_gateway_simulation_session import (
    DEVICE_ID,
    GATEWAY_ID,
    POINT_ID,
    _command,
    _dispatcher,
    _run_until_killed,
    _verify_recovered_rpc,
)
from tests.data_generator.scenarios.test_generation_target_ownership import _FleetWriter
from tests.industrial_gateway.lifecycle.test_reload_diagnostics import _listener, _view
from tests.support.process import free_port

pytestmark = [pytest.mark.module, pytest.mark.real_service, pytest.mark.reliability]
_DG_TOKEN = "WIND_HUB_LATE_STEP_DG"
_GW_TOKEN = "WIND_HUB_LATE_STEP_GATEWAY"
_SCENARIO = "late-step"


def _generator(pipe, root, params, weather):
    async def run():
        release = asyncio.Event()
        calls = []

        first_step = asyncio.Event()

        class StepBarrier(Runtime):
            async def _wait_step(self, deadline, failed):
                if writer.batches.qsize() or any(
                    g.completed_step for g in self.generations.values()
                ):
                    first_step.set()
                    await release.wait()
                await super()._wait_step(deadline, failed)

        class ObservedGenerator(DataGeneratorService):
            async def ListVariables(self, request, context):  # noqa: N802
                # 仅固定目录，输入准入、调度和执行查询走正式实现。
                assert request.device_id == DEVICE_ID
                return dg.ListVariablesResponse(
                    generation_state="RUNNING",
                    variables=[dg.ModelVariable(point_id=POINT_ID, writable=True, role="INPUT")],
                )

            async def UpdateVariables(self, request, context):  # noqa: N802
                receipt = await super().UpdateVariables(request, context)
                assert receipt.accepted
                calls.append(request.request_id)
                pipe.send((request.request_id, receipt.effective_step))
                # 强杀发生在模型接纳后、协议应答前，明确制造不确定写入。
                await release.wait()
                return receipt

        scenario = Scenario(
            scenario_id=_SCENARIO,
            version="1",
            description="F08",
            source={"kind": "simulation", "interval_seconds": 0.1},
            devices=(DEVICE_ID,),
            points={
                (DEVICE_ID, POINT_ID): {
                    "variable_id": "active_power_setpoint",
                    "data_type": "float64",
                }
            },
            mappings=(OutputMapping(DEVICE_ID, POINT_ID, OutputTarget("g1", "power")),),
            gateways={"g1": "test"},
            models={
                "model": {
                    "kind": "physical",
                    "device_kind": "wtg",
                    "parameters": params,
                    "weather_ref": "site-a",
                }
            },
            weather={"site-a": weather},
            bindings={DEVICE_ID: {"device_id": DEVICE_ID, "model_ref": "model"}},
        )
        caller = {
            "caller_id": "gateway",
            "token_env": _DG_TOKEN,
            "permissions": ["variables_update"],
        }
        settings = CurrentGeneratorSettings(
            {"security": {"callers": [caller]}}, {_SCENARIO: scenario}, "r1", None, root
        )
        writer = _FleetWriter()
        runtime = StepBarrier(settings, writer, history_reader=CsvHistoryReader())
        server = grpc.aio.server()
        dg_rpc.add_DataGeneratorServiceServicer_to_server(ObservedGenerator(runtime), server)
        port = server.add_insecure_port("127.0.0.1:0")
        await server.start()
        try:
            state = await runtime.start(_SCENARIO, None, "r1")
            await asyncio.wait_for(first_step.wait(), 8)
            initial_step = state.completed_step
            pipe.send(port)
            if await asyncio.to_thread(pipe.recv) == "advance":
                assert len(state.pending_inputs) == len(calls) == 1
                assert state.completed_step == initial_step
                release.set()
                assert (await writer.batches.get()).sequence == initial_step
                second = await asyncio.wait_for(writer.batches.get(), 8)
                assert second.sequence > initial_step
                assert runtime.counters["skipped_steps"] >= 1
                pipe.send((second.sequence, state.completed_step, second.points[0].value))
                assert await asyncio.to_thread(pipe.recv) == "evidence"
                pipe.send((calls, len(state.request_history), len(state.pending_inputs)))
                assert await asyncio.to_thread(pipe.recv) == "stop"
        finally:
            release.set()
            await server.stop(0)
            await runtime.shutdown()

    asyncio.run(run())


def _gateway(pipe, dg_port):
    async def run():
        caller = SimpleNamespace(caller_id="commander", token_env=_GW_TOKEN, permissions=("read",))
        view = _view(free_port())
        view.protocol = "modbus"
        view.settings.device_id = DEVICE_ID
        view.settings.listen_host = "127.0.0.1"
        view.settings.control = SimpleNamespace(
            enabled=True,
            target=SimpleNamespace(request_timeout_ms=5000),
            mappings=(SimpleNamespace(target_point_id=POINT_ID, variable_id="power"),),
            simulation=SimpleNamespace(
                endpoint=f"127.0.0.1:{dg_port}",
                token_env=_DG_TOKEN,
                scenario_id=_SCENARIO,
            ),
        )
        config = SimpleNamespace(
            service=SimpleNamespace(security=SimpleNamespace(callers=[caller])),
            revision="a" * 64,
            servers={GATEWAY_ID: view},
        )
        runtime = GatewayApplicationRuntime(
            config,
            build_listener=_listener,
            build_forwarder=lambda *args: AsyncMock(),
            observability=GatewayObservability(window_seconds=60, interval_ms=1000),
        )
        server = grpc.aio.server()
        gateway_rpc.add_IndustrialGatewayServiceServicer_to_server(
            GatewayGrpcService(runtime), server
        )
        port = server.add_insecure_port("127.0.0.1:0")
        try:
            await runtime.start()
            await runtime.start_server(GATEWAY_ID)
            await server.start()
            pipe.send((port, view.settings.listen_port))
            assert await asyncio.to_thread(pipe.recv) == "stop"
        finally:
            await server.stop(0)
            await runtime.stop()

    asyncio.run(run())


async def test_commander_kill_before_physical_step(
    make_params, make_weather_config, tmp_path, monkeypatch
):
    from uuid import uuid4

    for key in (_GW_TOKEN, _DG_TOKEN):
        monkeypatch.setenv(key, uuid4().hex + uuid4().hex)
    context = multiprocessing.get_context("spawn")
    services = []

    def launch(target, *args):
        parent, child = context.Pipe()
        process = context.Process(target=target, args=(child, *args))
        process.start()
        child.close()
        services.append((process, parent))
        return parent

    async def receive(pipe):
        assert await asyncio.to_thread(pipe.poll, 18)
        return pipe.recv()

    commander = None
    try:
        generator = launch(_generator, tmp_path, make_params("turbine"), make_weather_config())
        gateway = launch(_gateway, await receive(generator))
        rpc_port, port = await receive(gateway)
        target = port
        path = tmp_path / "commander.sqlite3"
        commander = context.Process(target=_run_until_killed, args=(path, target))
        commander.start()
        identity, effective_step = await receive(generator)
        commander.kill()
        await asyncio.to_thread(commander.join, 5)
        assert commander.exitcode == -signal.SIGKILL
        async with _dispatcher(path, target) as (executor, control):
            assert not await executor.isolate_device(DEVICE_ID)
            (old,) = await control.get_request("old", "em")
            assert old.command.command_id != identity
            await _verify_recovered_rpc(executor, control, old.command.command_id, False)
            with pytest.raises(RuntimeError, match="device unavailable"):
                await executor.accept([_command("next").spec], caller_id="em", request_id="next")
            generator.send("advance")
            sequence, completed, value = await receive(generator)
            assert sequence == completed and sequence >= effective_step and value == 1500.0
            assert not await executor.isolate_device(DEVICE_ID)
            (old,) = await control.get_request("old", "em")
            assert old.command.command_id != identity
            await _verify_recovered_rpc(executor, control, old.command.command_id, False)
            generator.send("evidence")
            assert await receive(generator) == ([identity], 1, 0)
    finally:
        if commander is not None and commander.is_alive():
            commander.kill()
            await asyncio.to_thread(commander.join, 5)
        codes = []
        for process, pipe in reversed(services):
            if process.is_alive():
                try:
                    pipe.send("stop")
                except (BrokenPipeError, ConnectionResetError):
                    process.kill()
            pipe.close()
            await asyncio.to_thread(process.join, 8)
            if process.is_alive():
                process.kill()
                await asyncio.to_thread(process.join)
            codes.append(process.exitcode)
        assert all(code == 0 for code in codes), codes
