"""离线装配真实服务配置、EE 跟踪算法与物理引擎，不签发网络联验资格。"""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from collector.infrastructure.runtime_config import collector_plan
from commander.infrastructure.runtime_config import commander_plan
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.settings import generator_settings
from data_generator.infrastructure.runtime_config import generator_plan, generator_shared_domain
from energy_evaluator.domain.services.response import Sample
from energy_evaluator.infrastructure.adapters.inbound.business import bind_source
from energy_evaluator.infrastructure.adapters.inbound.plans import prepare_tracking
from energy_evaluator.infrastructure.adapters.outbound.ledger import Snapshot
from energy_manager.infrastructure.business_units import business_number
from energy_manager.infrastructure.config.runtime_config import prepare_runtime
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from sink_service.infrastructure.runtime_config import sink_plan
from storage_service.infrastructure.adapters.inbound.config_adapter import current_storage_config
from tests.support.functional_preflight import check_vendor_mount, simulation_plan
from tests.support.functional_worlds import prepare

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


@pytest.mark.parametrize("manager", [False, True])
def test_functional_world(tmp_path: Path, manager: bool) -> None:
    root = tmp_path / "world"
    prepare(root, manager=manager)
    with pytest.raises(FileExistsError):
        prepare(root, manager=not manager)
    assert (root / "data.json").exists() is not manager
    assert (root / "dcems-scope.json").exists() is not manager
    if not manager:
        from hashlib import sha256

        scope = json.loads((root / "dcems-scope.json").read_text())
        assert scope["simulation_only"] and scope["farm"] == "simulation"
        assert scope["catalog_sha256"] == sha256((root / "data.json").read_bytes()).hexdigest()
        assert scope["config_hash"] == (root / "config_hash.txt").read_text().strip()
        assert [(t["gateway"], t["port"], t["simulated_device"]) for t in scope["targets"]] == [
            ("gateway-g1", 15021, "WTG_SIM01"),
            ("gateway-g1", 15022, "WTG_I104_SIM"),
            ("gateway-g1", 15023, "WTG_ADS_SIM"),
        ]
        repo = Path(__file__).resolve().parents[2]
        overlay = yaml.safe_load((repo / "tests/support/functional.dcems.compose.yaml").read_text())
        vendor = yaml.safe_load(
            (repo / "third_party/dc-ems/runtime/containerized/compose.yaml").read_text()
        )
        base = yaml.safe_load((repo / "deploy/compose.yaml").read_text())
        assert "plant_control" in base["services"]["gateway-g1"]["networks"]
        assert "plant_control" in vendor["services"]["dc-ems-server"]["networks"]
        assert overlay["networks"]["plant_control"] == vendor["networks"]["plant_control"]
        services = overlay["services"]
        assert services["sink"]["depends_on"]["gateway-g1"]["condition"] == "service_healthy"
        assert "50073" in services["gateway-g1"]["healthcheck"]["test"][-1]
        mounted = tmp_path / "mounted.json"
        mounted.write_bytes((root / "data.json").read_bytes())
        check_vendor_mount(root, mounted)
        mounted.write_text("{}")
        with pytest.raises(ValueError, match="DCEMS mounted"):
            check_vendor_mount(root, mounted)
        catalog = json.loads((root / "data.json").read_text())
        assert [(s["serverIp1"], s["port1"]) for s in catalog["edgeServers"]] == [
            (t["gateway"], t["port"]) for t in scope["targets"]
        ]
    binding = json.loads((root / "web-ee-binding.json").read_text())
    credentials = binding["credentials"]
    assert credentials["SetTaskState"] == "/run/windhub/ee-task"
    assert (
        len(
            {
                credentials[key]
                for key in (
                    "GetTaskState",
                    "SetTaskState",
                    "GetConfig",
                    "DeleteResults",
                    "StartReplay",
                )
            }
        )
        == 5
    )
    assert "CancelOperation" not in credentials
    reader = ConfigurationReader(root / "configuration.sqlite3")

    def source(
        kind: pb.ServiceType.ValueType, name: str
    ) -> ConfigSource[pb.ServiceRuntimeConfigResponse]:
        response = reader.get_runtime_config(kind, name)
        return ConfigSource(response.config_hash, response)

    for name in ("collector",):
        acquisition = collector_plan(reader.get_runtime_config(pb.SERVICE_COLLECTOR, name))
        assert len(acquisition.devices) == 7
        assert all(d.interval == 0.1 for d in acquisition.devices)
    for gateway, count in (
        [("gateway-g2", 7)] if manager else [("gateway-g1", 3), ("gateway-g2", 7)]
    ):
        servers = build_gateway_runtime(source(pb.SERVICE_GATEWAY, gateway)).servers
        assert len(servers) == count
        for server in servers.values():
            control = server.settings.control
            if control.target.endpoint:
                assert control.target.token_env == "WIND_HUB_COMMANDER_GATEWAY_TOKEN"
            if control.simulation:
                assert control.simulation.token_env == "WIND_HUB_GENERATOR_GATEWAY_TOKEN"
    _, history, _ = current_storage_config(source(pb.SERVICE_STORAGE, "storage-main"))
    assert history.kafka_topic == "windhub-history"
    commands_plan = commander_plan(source(pb.SERVICE_COMMANDER, "commander-main"))
    assert simulation_plan(root) == commands_plan
    routes = {r.device_id: r for r in commands_plan.routes if r.enabled}
    sink = reader.get_runtime_config(pb.SERVICE_SINK, "sink-main")
    plan = sink_plan(ConfigSource(sink.config_hash, sink))
    active = {d.delivery_id: d for d in plan.deliveries if d.enabled}
    history_routes = [d for k, d in active.items() if k.startswith("power_history_sim-")]
    business_routes = [d for k, d in active.items() if k.startswith("business_history_sim-")]
    realtime_routes = [d for k, d in active.items() if k.startswith("ems_power_sim-")]
    assert len(history_routes) == len(business_routes) == len(realtime_routes) == 7
    assert all(d.data_level == "protocol" for d in history_routes)
    assert all((d.mode, d.data_level) == ("reliable", "business") for d in business_routes)
    assert all(d.mode == "realtime" for d in realtime_routes)
    assert len({d.sink_id for d in history_routes + business_routes}) == 1
    assert sum(d.target_type == "gateway" for d in active.values()) == (0 if manager else 3)
    evaluator = reader.get_runtime_config(pb.SERVICE_ENERGY_EVALUATOR, "ee-main").energy_evaluator
    assert len(evaluator.tasks) == len(evaluator.sources) == 3
    devices = {}
    for business in evaluator.sources:
        assert business.topic == "windhub-evaluation"
        delivery = active[business.delivery_id]
        assert (delivery.mode, delivery.data_level) == ("reliable", "business")
        assert delivery.sink_id != history_routes[0].sink_id
        assert delivery.collector_id == "collector"
        collector = reader.get_runtime_config(pb.SERVICE_COLLECTOR, delivery.collector_id).collector
        selected = bind_source(evaluator.farm_id, business, collector, delivery.device_group)
        devices.update(selected)
    turbines = {"WTG_SIM01", "WTG_ADS_SIM", "WTG_I104_SIM"}
    assert set(routes) == turbines
    assert {r.protocol for r in routes.values()} == {"modbus", "ads", "iec104"}
    assert {t for task in evaluator.tasks for t in task.options.target_ids} == turbines
    assert all(t.start_on_boot and t.enabled for t in evaluator.tasks)
    assert evaluator.options.HasField("energy_manager_id") == manager
    if manager:
        config = reader.get_runtime_config(
            pb.SERVICE_ENERGY_MANAGER, evaluator.options.energy_manager_id
        )
        runtime = prepare_runtime(ConfigSource(config.config_hash, config))
        assert runtime.redis_binding is not None
        runtime.redis_binding.check_active()
        commands = [p for p in config.energy_manager.point_bindings if p.commander_point_id]
        for command in commands:
            (target,) = [
                p
                for p in routes[command.device_id].points
                if p.point_name == command.commander_point_id
            ]
            assert business_number(1000.0, command.unit, target.business_unit) == 1000000.0
        assert len(commands) == 6 and {p.device_id for p in commands} == turbines
        assert all(p.expected_commander_revision == sink.config_hash for p in commands)
    raw = reader.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    current = ConfigSource(raw.config_hash, raw)
    generator = generator_plan(current)
    scenarios = generator_settings(generator, generator_shared_domain(current, generator)).scenarios
    assert len(scenarios) == 1
    fields: dict[str, dict[str, str]] = {d: {} for d in turbines}
    for signal in (item for task in evaluator.tasks for item in task.options.signal_bindings):
        (point,) = [
            name
            for name, identity in devices[signal.device_id].points.items()
            if identity == (signal.business_point_id, signal.unit)
        ]
        fields[signal.device_id][signal.role] = point
    traces: dict[str, list[Sample]] = {d: [] for d in turbines}
    values = {}
    for scenario in scenarios.values():
        engine = PhysicalEngine(scenario)
        members = turbines.intersection(scenario.devices)
        assert members == turbines and "GRID_SIM01" in scenario.devices
        for name in members:
            engine.set_inputs(
                name,
                {
                    "active_power_setpoint": 1000000.0,
                    "control_mode": 1,
                    "remote_control_enabled": 1,
                },
            )
        for step in range(1, 12001):
            if step in (600, 1200):
                for name in members:
                    engine.set_inputs(
                        name, {"active_power_setpoint": 500000.0 if step == 600 else 1000000.0}
                    )
            q_steps = {3000: 100000, 3200: -100000, 3400: 0}
            if manager and step in q_steps:
                for name in members:
                    engine.set_inputs(name, {"reactive_power_setpoint": q_steps[step]})
            output = engine.advance(0.05, step)
            if manager and step - 150 in q_steps:
                requested = q_steps[step - 150]
                for name, prefix in (
                    ("WTG_SIM01", "sim"),
                    ("WTG_ADS_SIM", "ads"),
                    ("WTG_I104_SIM", "i104"),
                ):
                    assert output[name, prefix + "_q_feedback"] == requested
                    measurement = (
                        "sim_reactive_power__wtg_sim" if prefix == "sim" else "reactive_power"
                    )
                    assert output[name, measurement] == pytest.approx(requested, abs=1)
                assert output["GRID_SIM01", "sim_reactive_power__grid_sim"] == pytest.approx(
                    3 * requested, abs=3
                )
            assert output["GRID_SIM01", "sim_active_power__grid_sim"] == pytest.approx(
                sum(float(output[n, fields[n]["actual"]]) for n in members)
            )
            for name, echo in (
                ("WTG_SIM01", "sim_demand_feedback"),
                ("WTG_ADS_SIM", "ads_demand_feedback"),
                ("WTG_I104_SIM", "demand_feedback"),
            ):
                assert output[name, echo] == output[name, fields[name]["target"]]
            if step % 2:
                continue
            for name in members:
                data = {}
                for role, point in fields[name].items():
                    value = output[name, point]
                    assert isinstance(value, float)
                    data[role] = value
                assert data["wind"] > 0
                traces[name].append(
                    Sample(step * 50_000, data["target"], data["actual"], data["wind"])
                )
        values.update(output)
    if manager:
        assert ("GRID_SIM01", "sim_active_power__grid_sim") in values
        keys = set()
        for binding in config.energy_manager.point_bindings:
            if binding.redis_key:
                assert binding.redis_key not in keys
                keys.add(binding.redis_key)
                prefix, device_id, point_id = binding.redis_key.rsplit(":", 2)
                assert prefix == "windhub:simulation:collector"
                assert device_id == (binding.device_id or "GRID_SIM01")
                runtime_device = next(d for d in collector.devices if d.device_id == device_id)
                physical = next(
                    t
                    for t in collector.point_tables
                    if t.table_name == runtime_device.point_table_name
                )
                point = next(p for p in physical.points if p.point_name == point_id)
                assert (point.business_point_name, point.business_unit) == (
                    binding.business_point_id,
                    binding.unit,
                )
                assert (device_id, point_id) in values
                if binding.point_role in {
                    "local_state_rep",
                    "p_enabled",
                    "q_enabled",
                    "is_grid_connected",
                }:
                    assert values[device_id, point_id] is True
                if binding.point_role in {
                    "p_external",
                    "q_external",
                    "is_fault",
                    "is_maintenance",
                    "is_test",
                }:
                    assert values[device_id, point_id] is False
    for device, samples in traces.items():
        (task,) = (t for t in evaluator.tasks if device in t.options.target_ids)
        tracking = prepare_tracking(
            Snapshot(evaluator.bases[0], evaluator.rules[0], task, "tracking"), device
        )
        assert len(samples) == 6000
        assert samples[298].target == 1000000 and samples[299].target == 500000
        assert samples[599].target == 1000000
        down = tracking.fact(samples, 30_000_000, [])
        assert down and down.detail.reason == "COMPLETE" and not down.detail.gaps
        assert down.detail.original_verdict == "PASS"
        assert any(m.name == "rise_time_s" and m.value is not None for m in down.detail.metrics)
        # 同一风况序列中的反向阶跃不满足风速趋势条件，必须保留不适用裁决。
        up = tracking.fact(samples, 60_000_000, [])
        assert up and up.detail.original_verdict == "NOT_APPLICABLE"


@pytest.mark.asyncio
@pytest.mark.mock_service
@pytest.mark.parametrize("manager", [True, False])
async def test_automatic_feedback_uses_independent_simulated_telemetry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, manager: bool
) -> None:
    import json
    from datetime import UTC, datetime, timedelta

    from commander.domain.command import AcceptedCommand, CommandResult, CommandSpec, CommandState
    from commander.infrastructure.adapters.outbound.operations import load_operations
    from core.infrastructure.redis_reader import RedisReader
    from core.infrastructure.runtime_config import CurrentRuntimeConfig, RuntimeBootstrap

    root = tmp_path / "em"
    prepare(root, manager=manager)
    reader = ConfigurationReader(root / "configuration.sqlite3")

    async def fetch(boot, kind):
        response = reader.get_runtime_config(kind, boot.service_id)
        return CurrentRuntimeConfig(response.config_hash, response)

    monkeypatch.setattr(
        "commander.infrastructure.adapters.outbound.operations.get_runtime_config", fetch
    )
    bootstrap = RuntimeBootstrap("commander-main", "localhost:1")
    current = await fetch(bootstrap, pb.SERVICE_COMMANDER)
    guard = await load_operations(bootstrap, current, simulation_plan(root), ("sink-main",))
    assert len(guard.sources) == 6
    samples: dict[str, bytes] = {}

    async def read(self, keys):
        return [samples[k] for k in keys]

    monkeypatch.setattr(RedisReader, "mget", read)
    for candidates in guard.sources.values():
        (source,) = candidates
        signal = source.signal.signal_spec
        now = datetime.now(UTC)
        sent = now - timedelta(milliseconds=100)
        spec = CommandSpec(
            signal.device_id, signal.role.removeprefix("feedback:"), 500000.0, current.config_hash
        )
        assert spec.point_id != source.point
        command = AcceptedCommand(
            "cmd", "req", "energy_manager" if manager else "gateway", spec, sent, 1
        )
        result = CommandResult(
            command, CommandState.SUCCEEDED, None, None, None, now, dispatched_at=sent
        )
        row = {
            "wind_farm_id": "simulation",
            "collector_id": source.collector,
            "device_id": signal.device_id,
            "point_id": source.point,
            "point_table_id": source.table,
            "business_point_id": signal.point,
            "unit": signal.unit,
            "data_level": "business",
            "quality": "good",
            "sample_id": "s",
            "sample_time": sent.isoformat(),
            "value": 500000.0,
        }
        samples[source.key] = json.dumps(row).encode()
        assert await guard.observe(result) is None
        row["sample_time"] = now.isoformat()
        samples[source.key] = json.dumps(row).encode()
        evidence = await guard.observe(result)
        assert evidence and evidence.state == "CONFIRMED" and evidence.at == now
        from dataclasses import replace

        assert (
            await guard.observe(replace(result, command=replace(command, caller_id="task_manager")))
            is None
        )
        # 传输耗时不占用成功应答后的独立反馈窗口。
        slow = replace(result, dispatched_at=now - timedelta(seconds=3))
        fresh = await guard.observe(slow)
        assert fresh and fresh.state == "CONFIRMED" and fresh.at == now
        row["sample_time"] = sent.isoformat()
        samples[source.key] = json.dumps(row).encode()
        assert await guard.observe(slow) is None
        row["sample_time"] = now.isoformat()
        samples[source.key] = json.dumps(row).encode()
        expired = await guard.observe(replace(slow, completed_at=now - timedelta(seconds=2)))
        assert expired and expired.state == "TIMEOUT"
        row["quality"] = "bad"
        samples[source.key] = json.dumps(row).encode()
        assert await guard.observe(result) is None


def test_ee_task_controls_require_independent_capability_and_binding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from fastapi import FastAPI, Request

    from contracts import energy_evaluator_pb2 as ee
    from web_server.infrastructure.adapters.inbound import runtime
    from web_server.infrastructure.persistence.workspace import business_hash

    root = tmp_path / "world"
    prepare(root, manager=True)
    path = root / "configuration.sqlite3"
    binding = json.loads((root / "web-ee-binding.json").read_text())
    config = {"bindings": {"simulation": [binding]}}
    app = FastAPI()
    app.state.config = config
    request = Request({"type": "http", "app": app})
    methods = ["GetTaskState"]
    status = SimpleNamespace(runtime_state=2, config_hash=business_hash(path))

    def call(target, method, *args, **kwargs):
        if method == "GetServiceStatus":
            return status
        if method == "GetCapabilities":
            return SimpleNamespace(rpc_names=methods)
        assert method == "GetTaskState"
        return ee.TaskState(
            key=ee.TaskKey(**args[0]), enabled=True, requested=True, state="RUNNING"
        )

    monkeypatch.setattr(runtime, "call", call)
    monkeypatch.setattr(
        runtime, "instance_info", lambda _: SimpleNamespace(runtime_instance_id="ee")
    )

    def state():
        (row,) = runtime._read_states(
            request, path, "simulation", "task_evaluation", "tracking-WTG_SIM01", False
        )
        return row

    assert state()["actions"] == [] and "未声明" in state()["reason"]
    methods.append("SetTaskState")
    assert state()["actions"] == ["stop"]
    del binding["credentials"]["SetTaskState"]
    assert state()["actions"] == [] and "操作凭据" in state()["reason"]


def test_agc_renewal_uses_new_identity_with_original_expiry():
    from datetime import UTC, datetime, timedelta

    from tests.support.functional_agc import target

    now = datetime.now(UTC)
    steps = [
        target(p, now + timedelta(seconds=2 * i)) for i, p in enumerate((1500, 1500, 2250, 1200))
    ]
    assert len({s.request_id for s in steps}) == 4
    assert [s.target.p_agc_kw for s in steps] == [1500, 1500, 2250, 1200]
    assert all(
        s.expires_at.ToMicroseconds() - s.target_timestamp.ToMicroseconds() == 5000000
        for s in steps
    )
    with pytest.raises(ValueError):
        target(100000, now)


def test_archive_requires_matching_sets_for_each_instance():
    from hashlib import sha256

    from contracts import storage_service_pb2 as pb
    from tests.support.functional_archive import verify

    logs = [
        "Control archive ack instance=x items=1:stored,2:retryable",
        "Control archive ack instance=x items=2:duplicate",
        "Control archive final instance=x produced=2 confirmed=2 dropped=0",
    ]
    rows = [
        pb.ControlRecord(
            instance_id="x",
            seq=i,
            signal_id="p",
            farm_id="simulation",
            device_id="WTG_SIM01",
            evidence_id=sha256(f"x:{i}:p".encode()).hexdigest(),
        )
        for i in (1, 2)
    ]
    assert verify(logs, rows) == {"x": 2}
    for bad in (rows[:1], rows + rows[:1]):
        with pytest.raises(ValueError):
            verify(logs, bad)
    with pytest.raises(ValueError):
        verify(logs[1:], rows)
    with pytest.raises(ValueError):
        verify(logs + ["Commander has unresolved in-flight device I/O"], rows)


def test_capture_distinguishes_invalid_samples_from_missing_times():
    import pytest

    from tests.sink_service.kafka.test_iec104_reliable_projection import _batch
    from tests.support.frame import layout, roundtrip, route, wire
    from tests.support.functional_capture import source_lines

    b = _batch()
    b = b.model_copy(
        update={
            "samples": (
                b.samples[0].model_copy(
                    update={"point_id": "active_power", "quality": "not_collected", "value": None}
                ),
            )
        }
    )
    subject = route(b)
    data = wire(b)
    layouts = {subject: layout(b)}
    lines = source_lines(13, subject, roundtrip(b).batch_id, data, layouts)
    assert lines[1].endswith("active_power n 1 0")
    assert "not_collected" in lines[2]
    with pytest.raises(ValueError):
        source_lines(13, subject, "other", data, layouts)


def test_capture_uses_complete_broker_metadata():
    from tests.support.functional_capture import capture_partitions

    rows: list[dict[str, Any]] = [
        {
            "topic": name,
            "error_code": 0,
            "partitions": [{"partition": i, "error_code": 0} for i in (1, 0)],
        }
        for name in ("windhub-history", "windhub-evaluation")
    ]
    assert [p.partition for p in capture_partitions(rows)] == [0, 1, 0, 1]
    with pytest.raises(ValueError, match="missing"):
        capture_partitions(rows[:1])
    rows[1]["partitions"][0]["partition"] = 0
    with pytest.raises(ValueError, match="incomplete"):
        capture_partitions(rows)


def test_agc_observer_retains_unsettled_command():
    from contracts import energy_manager_pb2 as em
    from tests.support.functional_agc import DEVICES, observe

    pending: set[str] = set()
    update = em.CommandExecutionUpdate()
    item = update.items.add(
        command_id="old",
        device_id=DEVICES[0],
        channel=em.CONTROL_CHANNEL_P,
        progress=em.COMMAND_PROGRESS_PENDING,
    )
    observe(update, pending)
    assert pending == {"old"}
    item.progress = em.COMMAND_PROGRESS_APPLIED
    item.outcome = "CONFIRMED_SUCCESS"
    with pytest.raises(RuntimeError, match="unconfirmed"):
        observe(update, pending)
    assert pending == {"old"}
    item.io_settled = True
    observe(update, pending)
    assert not pending


def test_review_uses_live_interval_and_requires_disarm_receipt(tmp_path):
    from tests.support.functional_review import review

    log = tmp_path / "agc"
    grab = tmp_path / "grab"
    target = {"p_agc_kw": 1500}
    frames = [
        ("order", {"request_id": "r", "target": target, "expires_at": "2026-12-23T00:00:05Z"}),
        (
            "receipt",
            {
                "request_id": "r",
                "accepted_target": target,
                "accepted": True,
                "target_valid": True,
                "processed_at": "2026-12-23T00:00:01Z",
            },
        ),
        ("scope_order", {"request_id": "stop", "scope": "CONTROL_SCOPE_SERVICE"}),
        (
            "control_execution",
            {
                "data": {
                    "cycle_id": "p-223",
                    "items": [{"command_id": "old", "progress": "COMMAND_PROGRESS_PENDING"}],
                }
            },
        ),
    ]
    grab.write_text(
        "".join(
            f"V {i} GRID_SIM01 "
            + json.dumps(
                {
                    "point_id": "sim_active_power__grid_sim",
                    "sample_time": f"2026-12-23T00:00:0{i}Z",
                    "value": 1000 * i,
                    "quality": "good",
                }
            )
            + "\n"
            for i in range(6)
        )
    )
    for confirmed in (False, True):
        if confirmed:
            frames.append(
                (
                    "scope",
                    {
                        "accepted": True,
                        "request_id": "stop",
                        "processed_at": "2026-12-23T00:00:03Z",
                    },
                )
            )
        log.write_text("".join(json.dumps({"kind": k, "data": v}) + "\n" for k, v in frames))
        result = review(log, grab)
        assert result["disarm_confirmed"] == confirmed
        assert result["unconfirmed_requests"] == ([] if confirmed else ["stop"])
        assert result["unresolved_commands"] == {"old": "p-223"}
        assert result["stages"][0]["tail_grid_kw"] == (1.5 if confirmed else 2.5)


def test_unpaired_scope_cannot_truncate_agc_measurements(tmp_path):
    """无对应意图的回执不能缩短目标观测区间。"""
    from tests.support.functional_review import review

    target = {"p_agc_kw": 1500}
    at = "2026-12-23T00:00:01Z"
    frames = [
        ("order", {"request_id": "r", "target": target, "expires_at": "2026-12-23T00:00:05Z"}),
        (
            "receipt",
            {
                "request_id": "r",
                "accepted_target": target,
                "accepted": True,
                "target_valid": True,
                "processed_at": at,
            },
        ),
        ("scope", {"request_id": "orphan", "accepted": True, "processed_at": at}),
    ]
    log = tmp_path / "log"
    log.write_text("".join(json.dumps({"kind": k, "data": v}) + "\n" for k, v in frames))
    grab = tmp_path / "grab"
    point = {
        "point_id": "sim_active_power__grid_sim",
        "sample_time": "2026-12-23T00:00:02Z",
        "value": 1400000,
        "quality": "good",
    }
    grab.write_text("V 1 GRID_SIM01 " + json.dumps(point) + "\n")
    result = review(log, grab)
    assert not result["disarm_confirmed"]
    assert result["stages"][0]["tail_samples"] == 1
    assert result["tracking_windows"][0]["mae_kw"] == 100
    assert result["stages"][1]["tail_grid_kw"] is None
    # 同值目标在过期后重新生效，末段统计不得混入首段样本。
    with log.open("a") as out:
        for kind, data in frames[:2]:
            assert isinstance(data, dict)
            row = {**data, "request_id": "r2"}
            row["expires_at" if kind == "order" else "processed_at"] = (
                "2026-12-23T00:00:07Z" if kind == "order" else "2026-12-23T00:00:06Z"
            )
            print(json.dumps({"kind": kind, "data": row}), file=out)
    result = review(log, grab)
    assert len(result["tracking_windows"]) == 2 and result["expiry_gaps"] == 1
    assert result["stages"][0]["tail_samples"] == 0


@pytest.mark.parametrize("service", ["collector", "sink"])
def test_functional_world_keeps_reliable_ack_evidence(service: str) -> None:
    overlay = Path(__file__).parents[1] / "support" / "functional.compose.yaml"
    env = yaml.safe_load(overlay.read_text())["services"][service]["environment"]
    assert env.get("WIND_HUB_TRACE_LOG_ACK") == "1"


def test_feedback_state_is_independent_of_success() -> None:
    from tests.support.functional_feedback import feedback_state

    sent = "2026-12-24T00:00:00Z"
    timeout = {"state": "SUCCEEDED", "feedback_state": "TIMEOUT"}
    confirmed = {
        "state": "SUCCEEDED",
        "feedback_state": "CONFIRMED",
        "feedback_value": 1.0,
        "feedback_at": "2026-12-24T00:00:00.10Z",
    }
    assert feedback_state([timeout], sent, 1) == "TIMEOUT"
    assert feedback_state([confirmed], sent, 1) == "CONFIRMED"
    assert feedback_state([confirmed], sent, 2) == "INVALID"
    assert feedback_state([confirmed, timeout], sent, 1) == "CONFLICT"
    assert feedback_state([], sent, 1) == "MISSING"
    assert (
        feedback_state([{**confirmed, "feedback_at": "2026-12-24T00:00:01.01Z"}], sent, 1)
        == "INVALID"
    )


def test_clock_step_and_rate_are_separate(tmp_path: Path) -> None:
    from tests.support.functional_clock import diagnose

    path = tmp_path / "clock.tsv"
    header = "wall_ns\tmonotonic_ns\traw_ns\n"
    rows = [f"{i*100000000}\t{i*100000000}\t{i*100000000}\n" for i in range(1801)]
    path.write_text(header + "".join(rows))
    assert not diagnose(path)["review_required"]
    path.write_text(header + "".join(rows[:-1]) + "182225617000\t180000000000\t180011249000\n")
    assert len(diagnose(path)["jumps"]) == 1
    path.write_text(header + "".join(rows[:-1]) + "180000000000\t180000000000\t200000000000\n")
    result = diagnose(path)
    assert result["review_required"] and not result["jumps"]


@pytest.mark.parametrize("mode", [1, 2])
def test_rated_wind_transient_and_protection(tmp_path: Path, mode: int) -> None:
    """保持发行参数，覆盖原第 2382 步超速、长窗阵风和真实超速锁存。"""
    from data_generator.domain.services.turbine import Turbine

    root = tmp_path / "rated"
    prepare(root, manager=False)
    reader = ConfigurationReader(root / "configuration.sqlite3")
    raw = reader.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    current = ConfigSource(raw.config_hash, raw)
    plan = generator_plan(current)
    (scenario,) = generator_settings(
        plan, generator_shared_domain(current, plan)
    ).scenarios.values()
    engine = PhysicalEngine(scenario)
    turbines = [(name, m) for name, m in engine.models.items() if isinstance(m, Turbine)]
    assert len(turbines) == 3
    for name, _ in turbines:
        engine.set_inputs(
            name,
            {
                "control_mode": mode,
                "remote_control_enabled": 1,
                "active_power_setpoint": 2000000.0,
                "power_limit_setpoint": 2000000.0,
            },
        )
    for step in range(1, 12001):
        engine.advance(0.05, step)
        for name, m in turbines:
            assert isinstance(m.p["max_rotor_speed_rad_s"], float | int)
            assert not m.fault and 0 < m.omega <= float(m.p["max_rotor_speed_rad_s"])
            assert 0 <= engine.last[name]["active_power"] <= 2000000.01
    for name, m in turbines:
        assert engine.last[name]["active_power"] > 0
        assert isinstance(m.p["max_rotor_speed_rad_s"], float | int)
        m.omega = float(m.p["max_rotor_speed_rad_s"]) + 0.01
    for step in (12001, 12002):
        engine.advance(0.05, step)
        assert all(m.fault and engine.last[name]["active_power"] == 0 for name, m in turbines)


def test_avc_exclusive_targets():
    from datetime import UTC, datetime

    from contracts import energy_manager_pb2 as em
    from tests.support.functional_agc import target

    now = datetime.now(UTC)
    for step in (300, -300, 0):
        request = target(step, now, avc=True)
        assert request.control_mode == em.CONTROL_MODE_AVC
        assert request.target.HasField("q_avc_kvar") and request.target.q_avc_kvar == step
        with pytest.raises(ValueError):
            target(step, now)
    with pytest.raises(ValueError):
        target(1500, now, avc=True)


def test_vendor_isolation():
    from tests.support.functional_vendor import verify

    def container(role):
        return {
            "Id": role,
            "State": {"Running": True},
            "HostConfig": {"Privileged": False},
            "Config": {
                "Labels": {
                    "com.docker.compose.service": role,
                    "com.docker.compose.project": "new",
                    "windhub.test.plant-id": "isolated",
                }
            },
            "NetworkSettings": {
                "Networks": {
                    "plant_control": {
                        "NetworkID": "isolated",
                        "EndpointID": role,
                        "Aliases": [role],
                    },
                    "new_default": {},
                },
                "Ports": {"443/tcp": [{"HostIp": "127.0.0.1"}]},
            },
            "Mounts": [{"Destination": "/opt/dc-ems/data.json", "Type": "bind", "RW": False}],
        }

    server = container("dc-ems-server")
    gateway = container("gateway-g1")
    network = {
        "Id": "isolated",
        "Name": "plant_control",
        "Internal": True,
        "Containers": {c["Id"]: {"EndpointID": c["Id"]} for c in (server, gateway)},
    }
    verify(server, gateway, network, "new")
    for obj, key, bad in (
        (network, "Internal", False),
        (server["Mounts"][0], "RW", True),
        (server["NetworkSettings"]["Ports"]["443/tcp"][0], "HostIp", "0.0.0.0"),
        (network, "Containers", {}),
        (gateway["Config"]["Labels"], "windhub.test.plant-id", "old"),
    ):
        old = obj[key]
        obj[key] = bad
        with pytest.raises(ValueError):
            verify(server, gateway, network, "new")
        obj[key] = old


def test_chain_requires_same_model_and_execution(tmp_path):
    from tests.support.functional_chain import _FIELDS, check

    command: dict[str, Any] = {
        "command": "c",
        "device": "WTG_SIM01",
        "request": "r",
        "cycle": "t",
        "terminal": "CONFIRMED_SUCCESS",
        "feedback": "CONFIRMED",
        "applied": True,
        "model": ["WTG_SIM01", "APPLIED", "3", "g"],
    }
    path = tmp_path / "trace"
    rows = []
    for (stage, signal), marks in _FIELDS.items():
        info: dict[str, str | int] = dict.fromkeys(marks, "100")
        info.update(
            channel="q",
            step=3,
            generation_id="g",
            execution_id="e",
            state="SUCCEEDED" if signal == "T24" else "CONFIRMED",
        )
        rows.append(
            {
                "farm_id": "simulation",
                "device_id": "WTG_SIM01",
                "request_id": "r",
                "cycle_id": "t",
                "command_id": "c" if signal != "submit" else "",
                "quality": "GOOD",
                "config_hash": "h",
                "instance_id": stage,
                "stage": stage,
                "signal_id": signal,
                "value": {"value_text": json.dumps(info)},
            }
        )

    def verify():
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        return check(path, [command])[0]["issues"]

    assert not verify()
    command["model"][-1] = "old"
    assert "model" in verify()
    rows.append(rows[0])
    assert "binding=2" in verify()
    rows[:] = [r for r in rows if r["signal_id"] != "feedback"]
    assert "feedback=0" in verify()


def test_snapshot_conflicts_are_not_drain_success(tmp_path):
    from hashlib import sha256

    from google.protobuf.json_format import MessageToJson

    from contracts import storage_service_pb2 as storage
    from tests.support.functional_snapshots import compare

    broker, db = tmp_path / "k", tmp_path / "t"
    row = storage.ControlRecord(
        farm_id="simulation", stage="em_timing", instance_id="i", seq=1, evidence_id="id"
    )
    digest = sha256(row.SerializeToString(deterministic=True)).hexdigest()
    line = f"0 0 key i 1 em_timing id {digest}\n"
    broker.write_text(line + "END 1\n")
    db.write_text("")
    assert compare(broker, db)["missing"] == 1
    for seq in (1, 2):
        row.seq = seq
        db.write_text(MessageToJson(row, preserving_proto_field_name=True, indent=None))
        assert compare(broker, db)["conflicts"] == seq - 1
    broker.write_text(line * 2 + "END 2\n")
    with pytest.raises(ValueError, match="duplicate"):
        compare(broker, db)


def test_clock_coverage_excludes_partial_intervals(tmp_path):
    from tests.support.functional_clock import correlate

    grab = tmp_path / "grab"
    grab.write_text(
        "".join(f"P {i} d 1970-01-01T00:00:0{t}Z body\n" for i, t in enumerate((0, 2, 4, 3)))
    )
    report = {"start_ns": 1, "end_ns": 5000000000, "jumps": [[1200000000, 3100000000, 1, 2]]}
    gaps = correlate(report, grab)
    assert [g["covered"] for g in gaps] == [False, True, True]
    assert gaps[0]["overlap"] == [0] and gaps[-1]["gap_us"] == -1000000


def test_zero_reactive_target_is_observed(tmp_path):
    from tests.support.functional_review import review

    log = tmp_path / "avc"
    grab = tmp_path / "samples"
    request = {"request_id": "r", "target": {"q_avc_kvar": 0}, "expires_at": "2026-12-24T00:00:05Z"}
    receipt = {
        "accepted": True,
        "target_valid": True,
        "accepted_target": request["target"],
        "request_id": "r",
        "processed_at": "2026-12-24T00:00:01Z",
    }
    log.write_text(
        "".join(
            json.dumps({"kind": kind, "data": data}) + "\n"
            for kind, data in [("order", request), ("receipt", receipt)]
        )
    )
    point = {
        "point_id": "sim_reactive_power__grid_sim",
        "quality": "good",
        "value": -1000,
        "sample_time": "2026-12-24T00:00:03Z",
    }
    grab.write_text("V 1 GRID_SIM01 " + json.dumps(point) + "\n")
    result = review(log, grab, avc=True)
    assert result["tracking_windows"][0]["mae_kvar"] == 1


def test_clock_window_separates_rate_and_padding(tmp_path: Path) -> None:
    from tests.support.functional_clock import diagnose

    path = tmp_path / "probe"
    path.write_text(
        "wall_ns\tmonotonic_ns\traw_ns\n"
        + "".join(f"{i*100000000}\t{i*90000000}\t{i*100000000}\n" for i in range(6100))
    )
    window = diagnose(path, begin_ns=1_000_000_000)
    assert window["scheduled_periods"] == 5400 and window["mono_to_raw"] == 0.9
    assert not window["jumps"] and window["review_required"]
    with pytest.raises(ValueError, match="cover"):
        diagnose(path, begin_ns=100_000_000_000)


def test_simulation_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import functional_environment as env

    assert env.resources(62 << 30, 20, "functional")["AR150_TD_MIB"] == 2048
    assert env.resources(62 << 30, 20, "baseline")["AR150_GUARD_MIB"] == 690
    commands = []

    def invoke(*args: str) -> str:
        commands.append(args)
        if "inspect" in args:
            return '{"id":{"Name":"unlisted"}}'
        return "plant_control" if args[0] == "network" else ""

    monkeypatch.setattr(env, "docker", invoke)
    with pytest.raises(ValueError, match="unlisted"):
        env.clean(["dc-ems"], ["plant_control"], True)
    with pytest.raises(ValueError, match="invalid"):
        env.clean(["production"], [], True)
    assert all("rm" not in cmd for cmd in commands)


def test_clock_layers_do_not_claim_uncovered_jumps():
    from tests.support.functional_clock import compare_layers

    base = {"start_ns": 0, "end_ns": 60, "jumps": [[1, 9], [11, 18], [33, 45]]}
    peer = {
        "start_ns": 10,
        "end_ns": 50,
        "jumps": [[15, 20]],
        "raw_ns": None,
        "review_required": True,
    }
    result = compare_layers(base, peer)
    assert result["local_jumps"] == 2 and result["local_with_peer_overlap"] == 1
    with pytest.raises(ValueError, match="shared"):
        compare_layers(base, {**peer, "start_ns": 61, "end_ns": 65})


def test_pending_window_requires_actual_rows_and_same_generation(tmp_path):
    from tests.support.functional_pending import review

    log, source, broker = (tmp_path / n for n in ("run", "source", "broker"))
    log.write_text("PENDING owner 1 0\n")
    with pytest.raises(ValueError, match="pending"):
        review(log, source, broker)
    row = dict.fromkeys(
        (
            "delivery durable stream config_hash sink topic "
            "cluster_id topic_id batch_id record_id"
        ).split(),
        "v",
    )
    row.update(sha256="a" * 64, source_epoch="stream/group")
    log.write_text("PENDING owner 1 1\nRECORD " + json.dumps({**row, "sequence": 1}) + "\n")
    source.write_text("START 0 1 1\n1 v dev t digest\nEND 1\n")
    data = "START 0 1\nK v 0 0 " + "a" * 64 + " v v business dev t\nEND 1\n"
    broker.write_text('EPOCH {"v":["v","other"]}\n' + data)
    with pytest.raises(ValueError, match="generation"):
        review(log, source, broker)
    broker.write_text('EPOCH {"v":["v","v"]}\n' + data)
    assert review(log, source, broker)["states"] == {"unique": 1}
    log.write_text(log.read_text().replace('"sequence": 1', '"sequence": true'))
    with pytest.raises(ValueError, match="sequence"):
        review(log, source, broker)


def test_bounded_archive_stops_on_truncation(monkeypatch):
    import io
    from unittest.mock import Mock

    from contracts import storage_service_pb2 as storage
    from tests.support import functional_tdread as reader

    db = Mock()
    monkeypatch.setattr(reader, "_record", lambda _: storage.ControlRecord(farm_id="simulation"))
    name = "c_" + "a" * 64
    db.query.side_effect = [[(4,)], [(2,)], [(name,)], [(3,)], [(4,)], []]
    assert reader.export(db, io.StringIO(), 1) == (4, 2)
    assert "archived_at>3 AND archived_at<=4" in db.query.call_args_list[4].args[0]
    db.query.side_effect = [[(4,)], [(2,)], [(name,)], [(3,)], []]
    with pytest.raises(ValueError, match="incomplete"):
        reader.export(db, io.StringIO(), 1)


def test_clean_then_create_single_engine_plant(monkeypatch):
    from tests.support import functional_environment as env

    calls = []

    def fake(*args):
        calls.append(args)
        if args[1] == "create":
            return "a" * 64
        if args[1] == "inspect":
            return "plant_control true"
        return ""

    monkeypatch.setattr(env, "docker", fake)
    assert env.create_plant() == "a" * 64
    assert "--internal" in calls[1]
    assert calls[1][calls[1].index("--subnet") + 1] == "192.168.50.0/24"


@pytest.mark.asyncio
async def test_feedback_read_failure_is_local_to_one_command():
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from commander.application.feedback import observe_feedback
    from commander.domain.command import Feedback

    control = AsyncMock()
    items = [SimpleNamespace(command=SimpleNamespace(command_id=key)) for key in ("error", "ok")]
    control.feedback_pending.side_effect = [items, asyncio.CancelledError()]
    reply = Feedback("TIMEOUT")
    observe = AsyncMock(side_effect=[TimeoutError(), reply])
    with pytest.raises(asyncio.CancelledError):
        await observe_feedback(control, observe)
    control.append_feedback_many.assert_awaited_once_with((("ok", reply),))


def test_environment_cleanup_order_and_empty_recheck(monkeypatch):
    from unittest.mock import Mock

    from tests.support import functional_environment as env

    snapshot = {
        "container": ["dc-ems-server"],
        "network": ["plant_control"],
        "volume": ["dc-ems_logs"],
    }
    read = Mock(side_effect=[snapshot, {k: [] for k in snapshot}])
    run = Mock()
    monkeypatch.setattr(env, "inventory", read)
    monkeypatch.setattr(env, "docker", run)
    env.clean(["dc-ems"], ["plant_control"], True)
    assert read.call_count == 2
    assert [call.args[:2] for call in run.call_args_list] == [
        ("container", "stop"),
        ("container", "rm"),
        ("network", "rm"),
        ("volume", "rm"),
    ]
