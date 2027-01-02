"""实际隔离运行库、供给边界及技术执行门禁回归。"""

from __future__ import annotations

import json
import sqlite3
import struct
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from hat.drivers.iec101 import common as wire

from scripts import ci_gate
from tests.cross_module.requirements import DATA_SEGMENTS, segment_issues
from tests.e2e import test_dcems_control as control
from tests.e2e.test_three_exit import _modbus_float
from tests.support.qualification_cases import cases
from tests.support.qualification_inputs import inputs
from tests.support.qualification_quality import measurement
from tests.support.qualification_stack import INFRA, SERVICES, world_for
from tests.support.qualification_vendor import vendor_project

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.parametrize(
    "profile",
    [
        "data",
        "common",
        "storage_levels",
        "energy_manager_loop",
        "storage_quality",
        "capacity",
        "soak",
        "business_fault",
        "full_chain_fault",
        "scenario_matrix",
        "control",
        "three_exit",
    ],
)
def test_isolated_configuration(tmp_path: Path, profile: str) -> None:
    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as cfg
    from tests.support.functional_preflight import simulation_plan

    world = world_for(tmp_path, profile, 30)
    source = world / "configuration.sqlite3"
    expected = (world / "config_hash.txt").read_text().strip()
    reader = ConfigurationReader(source)
    roles = [
        (cfg.SERVICE_COLLECTOR, "collector"),
        (cfg.SERVICE_SINK, "sink-main"),
        (cfg.SERVICE_GATEWAY, "gateway-g2"),
        (cfg.SERVICE_STORAGE, "storage-main"),
        (cfg.SERVICE_DATA_GENERATOR, "data-generator"),
    ]
    if profile == "common":
        roles.append((cfg.SERVICE_GATEWAY, "gateway-g1"))
        # 角色校验不检查出站凭据，逐条核对三个实际启用的协议目标。
        with closing(sqlite3.connect(source)) as db:
            routes = [
                (device, json.loads(raw)["target"])
                for device, raw in db.execute(
                    "SELECT device_id,control FROM task_gateway "
                    "WHERE gateway_id='gateway-g1' AND enabled=1 ORDER BY device_id"
                )
            ]
        assert [device for device, _ in routes] == [
            "DCEMS_G1_ADS",
            "DCEMS_G1_IEC104",
            "DCEMS_G1_MODBUS",
        ]
        for _, target in routes:
            assert target["kind"] == "commander"
            assert target["token_env"] == "WIND_HUB_COMMANDER_GATEWAY_TOKEN"
    if profile in {"common", "energy_manager_loop", "control"}:
        simulation_plan(world, single=profile == "energy_manager_loop")
    assert {reader.get_runtime_config(r, k).config_hash for r, k in roles} == {expected}
    entries = {r: {"token_env": "WIND_HUB_INT_TEST_TOKEN"} for r in [*INFRA, *SERVICES]}
    data = cases(world, tmp_path, entries, "WIND_HUB_INT_", profile)
    if profile == "data":
        assert not segment_issues(entries, data["segments"], DATA_SEGMENTS)
        rows = data["segments"][DATA_SEGMENTS[0]]["protocols"].values()
        assert len({x["nats"]["subject"] for x in rows}) == 3
        assert len({x["redis"]["key"] for x in rows}) == 3
        assert len({x["generator"]["scenario_id"] for x in rows}) == 1
        assert all(x["tdengine"]["sql"].startswith("SELECT ") for x in rows)
    if profile == "storage_levels":
        assert len({v["tdengine_sql"] for v in data["storage_levels"].values()}) == 3
        for name, entry in data["storage_levels"].items():
            assert (" AS DOUBLE)" in entry["tdengine_sql"]) == (name != "RAW")
    if profile in {
        "control",
        "three_exit",
        "business_fault",
        "full_chain_fault",
        "scenario_matrix",
    }:
        with closing(sqlite3.connect(source)) as db:
            controls = {
                gateway: json.loads(raw)
                for gateway, raw in db.execute(
                    "SELECT gateway_id,control FROM task_gateway WHERE enabled=1 "
                    "AND device_id IN ('WTG_SIM01','DCEMS_G1_MODBUS')"
                )
            }
        assert controls["gateway-g1"]["target"]["kind"] == "commander"
        assert controls["gateway-g1"].get("simulation") is None
        assert controls["gateway-g2"]["simulation"]["scenario_id"]
    if profile in {"capacity", "soak"}:
        assert data["generator"]["device_id"] == "WTG_CAP001"
        with closing(sqlite3.connect(source)) as db:
            assert db.execute(
                "SELECT count(*) FROM inst_device WHERE model_id='wtg_capacity' AND enabled=1"
            ).fetchone() == (30,)
    if profile == "energy_manager_loop":
        with closing(sqlite3.connect(source)) as db:
            delivery_routes = set(
                db.execute(
                    "SELECT sink_id,delivery_mode FROM task_delivery WHERE enabled=1 AND retired=0"
                )
            )
            assert ("ems_redis", "realtime") in delivery_routes
            assert ("history_kafka", "reliable") in delivery_routes
            assert not db.execute(
                "SELECT 1 FROM task_delivery WHERE enabled=1 AND retired=0 "
                "AND sink_id IN (SELECT sink_id FROM inst_sink_ext_gateway)"
            ).fetchone()
        em = data["services"]["energy-manager"]
        assert em["exclusive_simulation"] and em["query_token_env"] != em["control_token_env"]


def test_execution_continues_after_block(monkeypatch: pytest.MonkeyPatch) -> None:
    called = []

    def stage(name: str, *args: Any, **kwargs: Any) -> tuple[str, dict[str, int]]:
        called.append(name)
        return ("BLOCKED" if len(called) == 1 else "PASS"), {}

    monkeypatch.setattr(ci_gate, "_run_pytest_verdict", stage)
    assert not ci_gate.system_gate("execution", None)
    assert called == ["cross-module-test", "full-chain-e2e", "system-safety"]


def test_reject_unowned_vendor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WIND_HUB_INT_VENDOR_PROJECT", "dc-ems")
    with pytest.raises(pytest.fail.Exception, match="isolated"):
        vendor_project("int", "control")


def test_explicit_invalid_input_never_triggers_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "input"
    path.write_text('{"isolated":false}')
    monkeypatch.setenv("WIND_HUB_INT_COMMON_MANIFEST", str(path))
    with pytest.raises(ValueError, match="isolated"), inputs("int", "test_common_real"):
        pytest.fail("invalid input accepted")


def test_quality_observation_uses_real_point_only() -> None:
    q = wire.MeasurementQuality(False, False, False, False, False)
    msg = wire.DataMsg(
        False,
        0,
        1,
        1001,
        wire.FloatingData(wire.FloatingValue(430.5), q),
        None,
        wire.DataResCause.INTERROGATED_STATION,
    )
    assert measurement(msg, "BAD").data.quality.invalid
    assert measurement(msg, "UNCERTAIN").data.quality.not_topical
    assert measurement(msg, "BAD").data.value == msg.data.value
    assert measurement(msg, "NOT_COLLECTED") is None
    other = msg._replace(io_address=1002)
    assert measurement(other, "NOT_COLLECTED") == other
    assert measurement(other, "BAD") == other
    assert measurement(msg, "GOOD") == msg


def test_raw_input_register_order() -> None:
    wire_data = struct.pack(">f", 134.5)
    assert _modbus_float(wire_data) == _modbus_float("\\x" + wire_data.hex()) == 134.5
    with pytest.raises(struct.error):
        _modbus_float(b"\x00")


def test_feedback_verifies_setpoint_and_observed_power_independently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime.now(UTC)

    def truth(spec: dict[str, Any], *args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        return [
            {"sequence": 8, "time": now, "value": 450000 if spec["point_id"] == "set" else 412000}
        ]

    monkeypatch.setattr(control, "_truth", truth)
    monkeypatch.setattr(
        control, "_power_feedback", lambda _, *, since: [{"value": 412000, "time": now}]
    )
    source = {"device_id": "WTG_SIM01", "point_id": "power"}
    dcems = {"source_device_id": "WTG_SIM01", "source_point_id": "power"}
    assert control._verified_feedback(dcems, source, "g", ("WTG_SIM01", "set"), 8, now, 450, 1)
    with pytest.raises(AssertionError):
        control._verified_feedback(dcems, source, "g", ("WTG_SIM01", "set"), 8, now, -450, 1)


def test_private_ledger_preserves_arguments_and_rejects_other_launchers() -> None:
    import sys

    from tests.support.qualification_storage import PRIVATE_PREFIX

    args = ["-p", "scripts.gate_nodes", "tests/storage_service", "-q"]
    command = [sys.executable, "-m", "pytest", *args]
    assert ci_gate._pytest_argv(command) == args
    assert ci_gate._pytest_argv([*PRIVATE_PREFIX, *command]) == args
    with pytest.raises(ValueError, match="launcher"):
        ci_gate._pytest_argv(["unshare", "--", *command])


def test_gateway_peer_credentials_match_only_their_own_peer(tmp_path: Path) -> None:
    from tests.support.qualification_stack import environment

    identities = []
    for _ in range(2):
        env = environment(tmp_path, "isolated", "candidate")
        for peer in ("GENERATOR", "COMMANDER"):
            token = env[f"WIND_HUB_{peer}_GATEWAY_TOKEN"]
            assert token and f"WIND_HUB_GATEWAY_{peer}_TOKEN" not in env
            identities.append(token)
        assert env["WIND_HUB_GATEWAY_CLI_TOKEN"] not in identities
    assert len(set(identities)) == 4


def test_isolated_network_rebind(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """重叠时仅替换本轮测试网，检查两侧监听地址和实际采集端点。"""
    from contextlib import ExitStack

    from tests.support import qualification_stack as stack

    calls = []

    def fake(*args: str) -> str:
        calls.append(args)
        if len(calls) == 1:
            raise stack.SubnetOverlapError
        return "owned"

    monkeypatch.setattr(stack, "docker", fake)
    with ExitStack() as cleanup:
        _, field = stack.reserve_network("scope", cleanup, "device_field", "192.168.40")
        assert field.startswith("10.")
        assert all("--internal" in args for args in calls)
    assert calls[-1] == ("network", "rm", "owned")
    world = world_for(tmp_path, "common", field=field, plant="192.168.56")
    with closing(sqlite3.connect(world / "configuration.sqlite3")) as db:
        for table, col in (("inst_device", "ip"), ("task_gateway", "listen_host")):
            values = {r[0] for r in db.execute(f"SELECT {col} FROM {table}")}
            assert field + ".10" in values and "192.168.56.10" in values
            assert not values.intersection({"192.168.40.10", "192.168.50.10"})


@pytest.mark.asyncio
async def test_storage_periods_match_enabled_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """同设备组多型号不能互相遮蔽，重复的同型号任务仍不推断周期。"""
    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as cfg
    from core.infrastructure.runtime_config import CurrentRuntimeConfig, RuntimeBootstrap
    from storage_service.infrastructure.adapters.outbound import trace_periods

    reader = ConfigurationReader(world_for(tmp_path, "common") / "configuration.sqlite3")

    def fetch(role: cfg.ServiceType.ValueType, service: str) -> CurrentRuntimeConfig:
        dto = reader.get_runtime_config(role, service)
        return CurrentRuntimeConfig(config_hash=dto.config_hash, config=dto)

    origin = RuntimeBootstrap("storage-main", "127.0.0.1:50051")
    source = fetch(cfg.SERVICE_STORAGE, "storage-main")
    collector = fetch(cfg.SERVICE_COLLECTOR, "collector")

    async def lookup(
        endpoint: RuntimeBootstrap, role: cfg.ServiceType.ValueType
    ) -> CurrentRuntimeConfig:
        if role == cfg.SERVICE_COLLECTOR:
            assert endpoint.service_id == "collector"
            return collector
        return fetch(role, endpoint.service_id)

    monkeypatch.setattr(trace_periods, "get_runtime_config", lookup)
    with pytest.raises(ValueError, match="farm not provisioned"):
        await trace_periods.resolve_periods(origin, source, "energy-manager-main", "")
    assert not await trace_periods.resolve_periods(origin, source, "", "")
    values = await trace_periods.resolve_periods(
        origin, source, "energy-manager-main", "simulation"
    )
    key = ("simulation", "simulation", "p_meas", source.config_hash)
    assert values[key] == 100_000_000
    tasks = collector.config.collector.tasks
    tasks.append(next(t for t in tasks if t.model_id == "grid_sim_physical"))
    more = await trace_periods.resolve_periods(origin, source, "energy-manager-main", "simulation")
    assert key not in more and more


def test_preflight_rejects_missing_farm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import qualification_stack as stack

    settings = {"WIND_HUB_CONTROL_EM_ID": "manager"}
    spec = {"services": {"storage": {"environment": settings}}}
    monkeypatch.setattr(stack, "docker", lambda *a, **kw: json.dumps(spec))
    with pytest.raises(ValueError, match="WIND_HUB_CONTROL_FARM_ID"):
        stack.model({"AR45_RUN": "unit"}, tmp_path, {"storage"})
    settings["WIND_HUB_CONTROL_EM_ID"] = ""
    assert stack.model({"AR45_RUN": "unit"}, tmp_path, {"storage"})


def test_channel_timeout_identifies_role(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import qualification_stack as stack

    monkeypatch.setattr(stack, "docker", lambda *_: "exited exit=1 oom=false")
    with pytest.raises(TimeoutError, match=r"role=storage .*state=exited exit=1 oom=false"):
        stack.wait_channel("storage", {"container": "lab", "endpoint": "127.0.0.1:0"}, timeout=0.05)


def test_storage_supply_owns_only_pv_and_battery(tmp_path: Path) -> None:
    """存储恢复场的光储由 PPC 分配，风机仍由原控制者独立控制。"""
    root = world_for(tmp_path, "storage")
    with closing(sqlite3.connect(root / "configuration.sqlite3")) as db:
        (row,) = db.execute(
            "SELECT scenario, model_parameters FROM task_data_generator WHERE enabled=1"
        ).fetchall()
    scenario, params = map(json.loads, row)
    for key in ("devices", "gateways"):
        ids = [item["device_id"] for item in scenario[key]]
        for name in ("WTG_SIM01", "PV_SIM01", "BESS_SIM01", "PPC_SIM01"):
            assert ids.count(name) == 1
    ppc = next(x for x in scenario["devices"] if x["device_id"] == "PPC_SIM01")
    control = params["models"][ppc["model_ref"]]["parameters"]
    assert set(control["participating_device_ids"]) == {"PV_SIM01", "BESS_SIM01"}
    assert set(control["allocation_weights"]) == {"PV_SIM01", "BESS_SIM01"}


def test_native_gateway_sources_are_active(tmp_path: Path) -> None:
    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as cfg
    from core.application.runtime_config_model import ConfigSource
    from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime

    world = world_for(
        tmp_path, "common", field="192.168.84", plant="192.168.85", native_outlets=True
    )
    path = world / "configuration.sqlite3"
    response = ConfigurationReader(path).get_runtime_config(cfg.SERVICE_GATEWAY, "gateway-g1")
    servers = build_gateway_runtime(ConfigSource(response.config_hash, response)).servers
    assert {(item.protocol, item.settings.listen_port) for item in servers.values()} == {
        ("modbus", 15021),
        ("iec104", 15022),
        ("ads", 15023),
    }
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute(
            "SELECT target_mappings FROM task_delivery_view JOIN inst_sink_ext_gateway "
            "USING(sink_id) WHERE effective_enabled AND NOT retired"
        ).fetchall()
        assert len(rows) == 3
        assert {m["source_device_id"] for (raw,) in rows for m in json.loads(raw)} == {
            "WTG_SIM01",
            "WTG_I104_SIM",
            "WTG_ADS_SIM",
        }


def test_control_safety_retains_physical_response(tmp_path: Path) -> None:
    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as cfg
    from core.application.runtime_config_model import ConfigSource
    from data_generator.application.physical_engine import PhysicalEngine
    from data_generator.application.settings import generator_settings
    from data_generator.infrastructure.runtime_config import generator_plan, generator_shared_domain

    path = world_for(tmp_path, "control_safety") / "configuration.sqlite3"
    response = ConfigurationReader(path).get_runtime_config(
        cfg.SERVICE_DATA_GENERATOR, "data-generator"
    )
    source = ConfigSource(response.config_hash, response)
    plan = generator_plan(source)
    settings = generator_settings(plan, generator_shared_domain(source, plan))
    for target in (400000, 450000):
        engine = PhysicalEngine(next(iter(settings.scenarios.values())))
        engine.set_inputs("WTG_SIM01", {"control_mode": 1.0})
        for step in range(1, 384):
            if step == 183:
                engine.set_inputs("WTG_SIM01", {"active_power_setpoint": float(target)})
            power = engine.advance_state(0.1, step)["WTG_SIM01"]["active_power"]
            if step == 183:
                assert power != target
            if step >= 330:
                assert abs(power - target) <= 2000


@pytest.mark.asyncio
async def test_quality_proxy_never_replays_after_forward(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import AsyncMock, Mock

    from hat.drivers import iec104

    from tests.support import qualification_quality as proxy

    client = Mock(is_open=True, async_close=AsyncMock())
    request = wire.InterrogationMsg(
        is_test=False,
        originator_address=0,
        asdu_address=1,
        request=20,
        is_negative_confirm=False,
        cause=wire.CommandReqCause.ACTIVATION,
    )
    client.receive = AsyncMock(return_value=[request])
    source = Mock(
        send=AsyncMock(),
        receive=AsyncMock(side_effect=ConnectionRefusedError),
        async_close=AsyncMock(),
    )
    connect = AsyncMock(side_effect=[ConnectionRefusedError, ConnectionRefusedError, source])
    monkeypatch.setattr(iec104, "connect", connect)
    with pytest.raises(ConnectionRefusedError):
        await proxy.session(client)
    assert connect.await_count == 3
    source.send.assert_awaited_once_with([request])
    source.async_close.assert_awaited_once()
    client.async_close.assert_awaited_once()
