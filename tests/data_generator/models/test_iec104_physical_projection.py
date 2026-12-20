"""IEC104 physical monitoring uses declared source units, not implicit wire casts."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.domain import BusinessPointId, Point, PointAccess, Quantity, Unit
from data_generator.application.output_mapping import encode_iec104_physical
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.settings import _scenario
from data_generator.domain.model import GeneratorError, Scalar
from data_generator.domain.scenario import Scenario

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.mark.parametrize(
    ("engineering", "expected"),
    [(0.0, 0), (1499.0, 1), (1501.0, 2), (-1499.0, -1), (32767000.0, 32767)],
)
def test_scaled_power_is_quantized_in_configured_native_units(
    engineering: float, expected: int
) -> None:
    metadata = {"iec104_scaled": {"scale": 1000.0, "offset": 0.0}}
    value = encode_iec104_physical(engineering, metadata)
    assert type(value) is int
    assert value == expected


def test_scaled_power_obeys_declared_offset_and_even_tie_rounding() -> None:
    metadata = {"iec104_scaled": {"scale": 1000.0, "offset": 100.0}}
    assert encode_iec104_physical(1600.0, metadata) == 2
    assert encode_iec104_physical(2600.0, metadata) == 2


@pytest.mark.parametrize(
    ("value", "metadata"),
    [
        (32768000.0, {"iec104_scaled": {"scale": 1000.0, "offset": 0.0}}),
        (-32769000.0, {"iec104_scaled": {"scale": 1000.0, "offset": 0.0}}),
        (float("nan"), {"iec104_scaled": {"scale": 1.0, "offset": 0.0}}),
        (float("inf"), {"iec104_scaled": {"scale": 1.0, "offset": 0.0}}),
        (2.0, {"iec104_scaled": {"scale": 0.0, "offset": 0.0}}),
        (2.0, {"iec104_scaled": {"scale": float("nan"), "offset": 0.0}}),
        (True, {"iec104_scaled": {"scale": 1.0, "offset": 0.0}}),
        ("5", {"iec104_scaled": {"scale": 1.0, "offset": 0.0}}),
    ],
)
def test_scaled_power_rejects_unencodable_values(
    value: Scalar, metadata: dict[str, object]
) -> None:
    with pytest.raises(GeneratorError, match="IEC104 scaled measurement"):
        encode_iec104_physical(value, metadata)


@pytest.mark.parametrize(("value", "expected"), [(0, False), (1, True), (True, True)])
def test_single_point_maps_only_declared_boolean_states(value: int | bool, expected: bool) -> None:
    assert encode_iec104_physical(value, {"iec104_single": True}) is expected


@pytest.mark.parametrize("value", [-1, 2, 0.0, 1.0, "1"])
def test_single_point_rejects_ambiguous_states(value: Scalar) -> None:
    with pytest.raises(GeneratorError, match="boolean state"):
        encode_iec104_physical(value, {"iec104_single": True})


def test_other_protocol_physical_outputs_keep_original_precision() -> None:
    assert encode_iec104_physical(1499.3, {"data_type": "float32"}) == 1499.3


def test_signed_negative_point_scale_is_not_implicitly_clipped() -> None:
    encoded = encode_iec104_physical(500.0, {"iec104_scaled": {"scale": -100.0, "offset": 0.0}})
    assert encoded == -5


def _turbine_scenario(make_params, make_weather_config) -> Scenario:
    return Scenario(
        scenario_id="iec104-wtg",
        version="1.0",
        description="source-unit physical monitoring",
        source={"kind": "simulation"},
        devices=("wtg",),
        points={
            ("wtg", "active_power"): {
                "data_type": "int32",
                "variable_id": "active_power",
                "iec104_scaled": {"scale": 1000.0, "offset": 0.0},
            },
            ("wtg", "device_running"): {
                "data_type": "bool",
                "variable_id": "running_status",
                "iec104_single": True,
            },
        },
        mappings=(),
        gateways={},
        models={
            "wtg-model": {
                "kind": "physical",
                "device_kind": "wtg",
                "parameters": make_params("turbine"),
                "weather_ref": "site-a",
            }
        },
        weather={"site-a": make_weather_config()},
        bindings={"wtg": {"device_id": "wtg", "model_ref": "wtg-model"}},
    )


def test_wtg_physical_generation_encodes_native_iec104_telemetry(
    make_params, make_weather_config
) -> None:
    scenario = _turbine_scenario(make_params, make_weather_config)
    engine = PhysicalEngine(scenario)
    result = engine.advance(0.05, 1)
    raw = result[("wtg", "active_power")]
    state = result[("wtg", "device_running")]
    assert type(raw) is int
    assert raw == round(engine.last["wtg"]["active_power"] / 1000)
    assert type(state) is bool
    assert state is bool(engine.last["wtg"]["running_status"])


def test_runtime_scenario_binds_stock_iec104_asdu_projection_from_point_table(
    make_params, make_weather_config
) -> None:
    power_unit = Unit(
        unit_id="kW",
        symbol="kW",
        quantity=Quantity("active_power"),
        scale_to_base=1000.0,
    )
    state_unit = Unit(unit_id="none", symbol="", quantity=Quantity("dimensionless"))
    points = {
        "active_power": Point(
            point_id="active_power",
            business_point_id=BusinessPointId("power"),
            source_unit=power_unit,
            access=PointAccess.READ,
            scale=2.0,
            offset=1.0,
            ext={"type": "M_ME_NB_1", "ca": 1, "ioa": 100},
        ),
        "active_power_setpoint": Point(
            point_id="active_power_setpoint",
            business_point_id=BusinessPointId("setpoint"),
            source_unit=power_unit,
            access=PointAccess.WRITE,
            ext={"type": "C_SE_NC_1", "ca": 1, "ioa": 102},
        ),
        "device_running": Point(
            point_id="device_running",
            business_point_id=BusinessPointId("running"),
            source_unit=state_unit,
            access=PointAccess.READ,
            ext={"type": "M_SP_NA_1", "ca": 1, "ioa": 101},
        ),
    }
    shared = SimpleNamespace(
        site=SimpleNamespace(
            devices={"wtg": SimpleNamespace(enabled=True, device_model_id="wtg-model")}
        ),
        device_models={"wtg-model": SimpleNamespace(point_table_id="pt")},
        point_tables={
            "pt": SimpleNamespace(protocol=SimpleNamespace(name="iec104"), points=points)
        },
        business_points={
            "power": SimpleNamespace(data_type=SimpleNamespace(value="int32")),
            "setpoint": SimpleNamespace(data_type=SimpleNamespace(value="float32")),
            "running": SimpleNamespace(data_type=SimpleNamespace(value="bool")),
        },
    )
    raw = {
        "source": {"kind": "simulation", "interval_seconds": 0.05},
        "version": "1.0",
        "devices": [
            {
                "device_id": "wtg",
                "model_ref": "wtg-model",
                "points": [
                    {"point_id": "active_power"},
                    {"point_id": "active_power_setpoint"},
                    {"point_id": "device_running", "variable_id": "running_status"},
                ],
            }
        ],
        "gateways": [
            {"device_id": "wtg", "gateway_id": "gw", "variable_mapping_policy": "point_name"}
        ],
    }
    model_parameters = {
        "models": {
            "wtg-model": {
                "kind": "physical",
                "device_kind": "wtg",
                "parameters": make_params("turbine"),
                "weather_ref": "site-a",
            }
        },
        "weather": {"site-a": make_weather_config()},
    }
    route = SimpleNamespace(
        effective_enabled=True,
        device_id="wtg",
        gateway_hostname="127.0.0.1",
        gateway_port=50051,
    )
    scenario = _scenario(
        raw,
        model_parameters,
        task_id="test-iec104",
        shared=shared,
        routes={"gw": route},
    )
    encoded = scenario.points[("wtg", "active_power")]["iec104_scaled"]
    assert encoded == {"scale": 2000.0, "offset": 1000.0}
    assert scenario.points[("wtg", "device_running")]["iec104_single"] is True
    assert scenario.points[("wtg", "active_power_setpoint")]["iec104_float"] == {
        "scale": 1000.0,
        "offset": 0.0,
    }
    engine = PhysicalEngine(scenario)
    values = engine.advance(0.05, 1)
    assert type(values[("wtg", "active_power")]) is int
    assert type(values[("wtg", "device_running")]) is bool
    assert values[("wtg", "active_power_setpoint")] == pytest.approx(
        engine.last["wtg"]["active_power_setpoint"] / 1000.0
    )


@pytest.mark.parametrize(
    ("engineering", "expected"),
    [(1_500_250.0, 1500.25), (0.0, 0.0), (-2000.0, -2.0)],
)
def test_iec104_float_asdu_uses_declared_source_unit(engineering: float, expected: float) -> None:
    assert encode_iec104_physical(
        engineering,
        {"iec104_float": {"scale": 1000.0, "offset": 0.0}},
    ) == pytest.approx(expected)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), True, "5"])
def test_iec104_float_asdu_rejects_invalid_physical_value(value: Scalar) -> None:
    with pytest.raises(GeneratorError, match="IEC104 floating measurement"):
        encode_iec104_physical(value, {"iec104_float": {"scale": 1000.0, "offset": 0.0}})


@pytest.mark.asyncio
async def test_diagnose_preserves_physical_generation(
    make_params, make_weather_config, tmp_path
) -> None:
    """对照健康、故障和未知目标诊断前后的风机模型与运行状态。"""
    from copy import deepcopy
    from typing import Any

    import grpc

    from contracts import common_pb2 as common
    from contracts import common_pb2_grpc as rpc
    from data_generator.application.runtime import GenerationState, Runtime
    from data_generator.application.settings import CurrentGeneratorSettings
    from data_generator.infrastructure.adapters.inbound.service import GeneratorCommonService

    scenario = _turbine_scenario(make_params, make_weather_config)
    engine = PhysicalEngine(scenario)
    engine.advance(0.05, 1)
    settings = CurrentGeneratorSettings({}, {scenario.scenario_id: scenario}, "r1", None, tmp_path)
    unused: Any = object()
    runtime = Runtime(settings, unused, history_reader=unused)
    state = GenerationState(
        "g1",
        scenario,
        settings,
        actual_state="RUNNING",
        physical_engine=engine,
        current_step=1,
        completed_step=1,
    )
    runtime.generations["g1"] = state

    def snapshot() -> tuple[Any, ...]:
        return deepcopy(
            (
                engine.last,
                engine.inputs,
                state.current_step,
                state.completed_step,
                state.desired_state,
                state.actual_state,
                state.pending_inputs,
                state.request_history,
                runtime.counters,
                runtime.last_targets,
                list(runtime.events),
            )
        )

    server = grpc.aio.server()
    rpc.add_CommonServiceServicer_to_server(GeneratorCommonService(runtime, unused, "dg"), server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            stub = rpc.CommonServiceStub(channel)
            for actual, overall, status in (
                ("RUNNING", "READY", "PASS"),
                ("FAILED", "DEGRADED", "FAIL"),
            ):
                state.actual_state = actual
                before = snapshot()
                for target in ("dg", "g1"):
                    reply = await stub.Diagnose(common.DiagnoseRequest(target_id=target), timeout=3)
                    assert reply.overall_status == overall
                    assert [(s.stage, s.status) for s in reply.stages] == [("g1", status)]
                    assert reply.stages[0].HasField("observed_at")
                    assert snapshot() == before
                with pytest.raises(grpc.aio.AioRpcError) as unknown:
                    await stub.Diagnose(common.DiagnoseRequest(target_id="absent"), timeout=3)
                assert unknown.value.code() == grpc.StatusCode.NOT_FOUND
                assert runtime.generations["g1"] is state and state.physical_engine is engine
                assert snapshot() == before
    finally:
        await server.stop(0)


@pytest.mark.asyncio
async def test_physical_generation_state_does_not_cross_stop(
    make_params,
    make_weather_config,
    tmp_path,
) -> None:
    """运行真实风机积分器，停止和再启动之间不得共享引擎、步号或输入队列。"""
    import asyncio
    from copy import deepcopy
    from dataclasses import replace

    from data_generator.application.runtime import Runtime
    from data_generator.application.settings import CurrentGeneratorSettings
    from data_generator.domain.model import OutputMapping, OutputTarget
    from tests.data_generator.scenarios.test_generation_target_ownership import _FleetWriter

    scenario = replace(
        _turbine_scenario(make_params, make_weather_config),
        source={"kind": "simulation", "interval_seconds": 0.05},
        mappings=(OutputMapping("wtg", "active_power", OutputTarget("g1", "power")),),
        gateways={"g1": "test"},
    )
    settings = CurrentGeneratorSettings({}, {scenario.scenario_id: scenario}, "r1", None, tmp_path)
    writer = _FleetWriter()
    runtime = Runtime(settings, writer, history_reader=None)
    try:
        async with asyncio.timeout(12):
            first = await runtime.start(scenario.scenario_id, None, "r1")
            for _ in range(3):
                batch = await writer.batches.get()
                assert first.completed_step == batch.sequence
                assert first.physical_engine is not None
                assert batch.source_id == first.generation_id
            await runtime.stop(first.generation_id, "r1")
            assert first.actual_state == "STOPPED" and not writer.claims
            frozen = deepcopy(first.physical_engine.last)
            step = first.completed_step
            with pytest.raises(GeneratorError, match="revision"):
                await runtime.start(scenario.scenario_id, None, "stale")
            assert not writer.claims
            new = await runtime.start(scenario.scenario_id, None, "r1")
            new_batch = await writer.batches.get()
            assert new_batch.source_id == new.generation_id != first.generation_id
            assert (
                new.physical_engine is not None and new.physical_engine is not first.physical_engine
            )
            assert new.completed_step == new_batch.sequence
            assert not new.pending_inputs and not new.request_history
            assert first.completed_step == step and first.physical_engine.last == frozen
            assert first.desired_state == first.actual_state == "STOPPED"
    finally:
        await runtime.shutdown()
