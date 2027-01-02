"""核查独立接线草案及拒绝路径。"""

import json
import sqlite3
from pathlib import Path

import pytest

from scripts.deployment.station_plan import _check, plan

_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("count", [1, 3, 30])
def test_wiring(count: int) -> None:
    slots = {i: f"192.0.2.{i}" for i in range(1, count + 1)}
    result = plan(slots)
    assert result["production_ready"] is False
    assert result["routes"] == plan(dict(reversed(list(slots.items()))))["routes"]
    assert all(not x["commands_enabled"] for x in result["routes"])
    data = result["vendor_fragment"]
    assert [x["port1"] for x in data["edgeServers"]] == list(range(15020, 15021 + count))
    assert len(data["edgeaddrset"]) == 63
    assert "192.0.2." not in json.dumps(data)
    assert data["devices"][0]["deviceId"] == "fp"


def test_sparse_shrink() -> None:
    slots = {1: "192.0.2.1", 3: "192.0.2.3"}
    assert plan(slots)["routes"][-1] == plan({**slots, 2: "192.0.2.2"})["routes"][-1]


@pytest.mark.parametrize(
    "slots",
    [{}, {0: "192.0.2.1"}, {1: "invalid"}, {1: "192.0.2.1", 2: "192.0.2.1"}, {1: "127.0.0.1"}],
)
def test_bad_inventory(slots: dict[int, str]) -> None:
    with pytest.raises(ValueError):
        plan(slots)


@pytest.mark.parametrize(
    ("index", "field", "value"),
    [
        (50, "addr", "1.4.42002"),
        (49, "isCtrl", True),
        (0, "addr", "1.4.42002"),
        (49, "highBit", 1),
        (49, "addr", "1.4.65535"),
    ],
)
def test_bad_contract(index: int, field: str, value: object) -> None:
    points = json.loads(
        (_ROOT / "scripts/deployment/station_points.json").read_text(encoding="utf-8")
    )["points"]
    points[index]["edge"][field] = value
    db = sqlite3.connect(
        (_ROOT / "deploy/windhub_configuration.sqlite3").as_uri() + "?mode=ro", uri=True
    )
    try:
        with pytest.raises(ValueError):
            _check(db, points)
    finally:
        db.close()


@pytest.mark.parametrize("count", [1, 3, 10, 30])
def test_isolated_bundle(count: int, tmp_path: Path) -> None:
    import hashlib
    from contextlib import closing

    from scripts.deployment.station_bundle import build

    output = tmp_path / "preview"
    build(output, count=count)
    for mode in ("em", "dcems"):
        folder = output / "candidate" / mode
        info = json.loads((folder / "manifest.json").read_text())
        assert info["turbines"] == count
        assert not info["production_ready"] and not info["initial_control"]
        for name, digest in info["sha256"].items():
            path = folder / name
            assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
            assert path.stat().st_mode & 0o077 == 0
        with closing(sqlite3.connect(folder / "configuration.sqlite3")) as db:
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            tasks = db.execute(
                "SELECT id FROM task_collector WHERE enabled AND NOT retired"
            ).fetchall()
            for (task,) in tasks:
                assert db.execute(
                    "SELECT data_level,sampling_multiplier FROM task_delivery "
                    "WHERE collector_task_id=? AND sink_id='history_kafka' "
                    "AND enabled AND NOT retired AND delivery_mode='reliable' ORDER BY data_level",
                    (task,),
                ).fetchall() == [("business", 1), ("protocol", 1)]
            assert db.execute(
                "select count(*) from task_gateway where enabled and gateway_id='gateway-g2'"
            ).fetchone() == (count + 7,)
            assert db.execute(
                "select count(*) from task_gateway where enabled and gateway_id='gateway-g1'"
            ).fetchone() == ((count + 1 if mode == "dcems" else 0),)
        assert (folder / "data.json").exists() == (mode == "dcems")
    vendor = json.loads((output / "candidate/dcems/data.json").read_text())
    config = {r["varPath"]: r["val"] for r in vendor["emsConfig"]}
    assert int(config["iWTUnits"]) == count
    assert int(config["fWFContractCapacity"]) == count * 2000
    assert len(vendor["devices"]) == count + 1
    assert len(vendor["edgeaddrset"]) == 63
    for item in vendor["emsConfig"]:
        if item["varPath"] in {
            "emsActPowerEnable",
            "emsReactPowerEnable",
            "actInertiaModeEnable",
            "freReactModEnable",
        }:
            assert item["val"] == item["initVal"] == "false"
    with pytest.raises(FileExistsError):
        build(output, count=count)


def test_reject_register_overlap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts.deployment.station_bundle import build

    read = Path.read_text

    def changed(path: Path, *args: object, **kwargs: object) -> str:
        if path.name == "station_points.json":
            data = json.loads(read(path))
            data["points"][49]["g2"]["address"] = 1
            return json.dumps(data)
        return read(path, encoding="utf-8")

    monkeypatch.setattr(Path, "read_text", changed)
    with pytest.raises(ValueError, match="overlapping"):
        build(tmp_path / "bad", count=1)
    assert not (tmp_path / "bad").exists()


def test_field_inventory(tmp_path: Path) -> None:
    from contextlib import closing

    from scripts.deployment.station_inventory import preview

    ips = ["192.0.2.17", "192.0.2.3"]
    output = tmp_path / "field"
    preview(output, ips, "192.0.2.10")
    for mode in ("em", "dcems"):
        folder = output / "preview" / mode
        manifest = json.loads((folder / "manifest.json").read_text())
        assert manifest["services_enabled"] is False
        with closing(sqlite3.connect(folder / "configuration.sqlite3")) as db:
            assert db.execute(
                "SELECT ip,port FROM inst_device "
                "WHERE model_id='wtg_sim_physical' AND enabled ORDER BY id"
            ).fetchall() == [(ip, 502) for ip in ips]
            assert not db.execute("SELECT 1 FROM task_data_generator").fetchall()
            assert not db.execute(
                "SELECT 1 FROM task_gateway WHERE json_type(control,'$.simulation') IS NOT NULL"
            ).fetchall()
            assert db.execute(
                "SELECT id,protocol,port FROM inst_device WHERE id IN "
                "('AGC01','AVC01','FAST01','SUB01') ORDER BY id"
            ).fetchall() == [
                ("AGC01", "iec104", 2404),
                ("AVC01", "iec104", 2404),
                ("FAST01", "modbus", 502),
                ("SUB01", "iec104", 2404),
            ]
            for table in (
                "serv_data_generator",
                "serv_gateway",
                "serv_commander",
                "serv_energy_manager",
                "serv_collector",
                "serv_sink",
                "serv_energy_evaluator",
                "serv_storage",
                "task_commander",
            ):
                assert not db.execute(f"SELECT 1 FROM {table} WHERE enabled").fetchall()
    with pytest.raises(ValueError):
        preview(tmp_path / "conflict", ips, ips[1])
    assert not (tmp_path / "conflict").exists()


@pytest.mark.parametrize("remote", [False, True])
def test_vendor_control_contract(tmp_path: Path, remote: bool) -> None:
    """厂商写定位器逐机与 G1 控制授权一致，保留轮询不代表允许写入。"""
    from contextlib import closing

    from scripts.deployment.station_bundle import build

    folder = tmp_path / "bundle"
    build(folder, count=3, simulate_remote=remote)
    folder = folder / "candidate" / "dcems"
    data = json.loads((folder / "data.json").read_text())
    for section in ("emsPoint", "pagepoints"):
        assert {r["unit"] for r in data[section] if r["varPath"] == "freReactDst"} == {"kVar"}
    settings = {r["varPath"]: r for r in data["emsConfig"]}
    for key, value in (("iInertiaDstModel", "0"), ("fcWTIneriaWType", "0"), ("actInertiaCoe", "1")):
        assert settings[key]["val"] == settings[key]["initVal"] == value
    points = {row["varPath"]: row for row in data["edgeaddrset"]}
    pvr = points["freReactDst"]
    assert (pvr["addr"], pvr["dataType"], pvr["coe"], pvr["plus"]) == ("1.4.42015", "F", None, None)
    expected = {"ctrlActPow", "ctrlReActPow"}
    if remote:
        expected.update(
            {
                "ctrlStart",
                "ctrlStop",
                "emsActPowerSetInertia",
                "emsActCtrlMode",
                "emsReactPowerSetStatusWrite",
            }
        )
    assert {key for key, r in points.items() if r["isCtrl"]} == expected
    assert not points["ctrlReset"]["isCtrl"] and not points["emsActPowerChangeRate"]["isCtrl"]
    with closing(sqlite3.connect(folder / "configuration.sqlite3")) as db:
        assert db.execute(
            "SELECT raw_unit,scale,offset FROM pt_point WHERE name='freReactDst' "
            "AND set_id='station_g1'"
        ).fetchone() == ("kilovar", 1, 0)
        controls = db.execute(
            "SELECT control FROM task_gateway WHERE enabled AND "
            "gateway_id='gateway-g1' AND device_id LIKE 'g1-WTG%'"
        ).fetchall()
        assert len(controls) == 3
        for (raw,) in controls:
            mappings = json.loads(raw)["mappings"]
            assert {m["variable_id"] for m in mappings} == expected
            for entry in mappings:
                assert entry["value_scale"] == (
                    1000
                    if entry["variable_id"]
                    in {"ctrlActPow", "ctrlReActPow", "emsActPowerSetInertia"}
                    else 1
                )


def test_ten_turbine_control_supply(tmp_path: Path) -> None:
    """独立验证十机与三机供给不可混用，G1 仅向同号风机转发。"""
    from contextlib import closing

    from tests.support.functional_preflight import check_vendor_mount, simulation_plan
    from tests.support.qualification_cases import cases
    from tests.support.qualification_stack import INFRA, SERVICES, world_for

    world = world_for(tmp_path, "control_matrix")
    check_vendor_mount(world, world / "data.json", matrix=True)
    with pytest.raises(ValueError):
        simulation_plan(world)
    wrong = tmp_path / "wrong.json"
    wrong.write_text("{}")
    with pytest.raises(ValueError):
        check_vendor_mount(world, wrong, matrix=True)
    data = cases(
        world,
        tmp_path,
        {name: {} for name in [*INFRA, *SERVICES]},
        "WIND_HUB_D12_",
        "control_matrix",
    )
    assert data["generator"]["device_id"] == "WTG_SIM01"
    with closing(sqlite3.connect(world / "configuration.sqlite3")) as db:
        for index in range(1, 11):
            device = f"WTG_SIM{index:02d}"
            ((raw,),) = db.execute(
                "SELECT control FROM task_gateway WHERE enabled "
                "AND gateway_id='gateway-g1' AND listen_port=?",
                (15020 + index,),
            )
            control = json.loads(raw)
            assert control["enabled"]
            assert {m["target_device_id"] for m in control["mappings"]} == {device}
            assert {m["variable_id"] for m in control["mappings"]} == {
                "ctrlActPow",
                "ctrlReActPow",
                "ctrlStart",
                "ctrlStop",
                "emsActCtrlMode",
                "emsActPowerSetInertia",
                "emsReactPowerSetStatusWrite",
            }


def test_feedback_review_is_bound_to_simulation_and_devices(tmp_path: Path) -> None:
    from scripts.deployment.station_bundle import build

    build(tmp_path / "check", count=1, simulate_remote=True)
    reviews = {
        m: json.loads((tmp_path / "check" / "candidate" / m / "manifest.json").read_text())[
            "feedback"
        ]["digest"]
        for m in ("em", "dcems")
    }
    with pytest.raises(ValueError, match="both simulation feedback"):
        build(tmp_path / "field", count=1, feedback_reviews=reviews)
    with pytest.raises(ValueError, match="review mismatch"):
        build(tmp_path / "changed", count=2, simulate_remote=True, feedback_reviews=reviews)
    assert not (tmp_path / "changed").exists()


def test_internal_frequency_and_ten_turbine_admission(tmp_path: Path) -> None:
    from contextlib import closing

    from configuration_service.infrastructure.persistence.energy_runtime import (
        assemble_energy_manager,
    )
    from contracts import energy_manager_config_pb2 as cfg
    from scripts.deployment.station_bundle import build
    from scripts.deployment.station_services import EM

    output = tmp_path / "station"
    build(output, count=10, internal=frozenset({"PFR"}), simulate_remote=True)
    for scenario in ("em", "dcems"):
        folder = output / "candidate" / scenario
        report = json.loads((folder / "manifest.json").read_text())
        assert report["commander_capacity"] == {"required_points": 20, "max_batch_size": 20}
        with closing(sqlite3.connect(folder / "configuration.sqlite3")) as db:
            db.row_factory = sqlite3.Row
            assert (
                db.execute(
                    "SELECT max_batch_size FROM serv_commander WHERE id='commander-main'"
                ).fetchone()[0]
                == 20
            )
            if scenario == "em":
                row = db.execute(
                    "SELECT options FROM serv_energy_manager_mode "
                    "WHERE service_id=? AND control_mode='PFR'",
                    (EM,),
                ).fetchone()
                mode = cfg.EnergyControlModeOptions.FromString(row[0])
                assert (mode.target_kind, mode.pfr_target_mode, mode.k_agc_set) == (
                    "increment",
                    1,
                    0.0,
                )
                assemble_energy_manager(db, EM)
                db.execute(
                    "UPDATE serv_commander SET max_pending_global=1, max_pending_per_device=1 "
                    "WHERE id='commander-main'"
                )
                assemble_energy_manager(db, EM)
                db.execute("UPDATE serv_commander SET max_batch_size=19 WHERE id='commander-main'")
                with pytest.raises(ValueError, match="batch capacity"):
                    assemble_energy_manager(db, EM)
                db.rollback()
                mode.pfr_target_mode = 0
                db.execute(
                    "UPDATE serv_energy_manager_mode SET options=? "
                    "WHERE service_id=? AND control_mode='PFR'",
                    (mode.SerializeToString(), EM),
                )
                with pytest.raises(ValueError, match="increment requires mode 1"):
                    assemble_energy_manager(db, EM)


@pytest.mark.parametrize(("existing", "expected"), [(32, 100), (120, 120)])
def test_hundred_device_control_capacity(existing: int, expected: int) -> None:
    from contextlib import closing

    from scripts.deployment.station_bundle import _control_capacity

    devices = [f"WT{i:03}" for i in range(100)]
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE serv_commander (id, enabled, max_batch_size, max_concurrency,
                max_pending_global, max_pending_per_device);
            CREATE TABLE task_commander (device_id, commander_id, enabled);
        """)
        db.execute("INSERT INTO serv_commander VALUES(1,1,20,?,1000,10)", (existing,))
        db.executemany("INSERT INTO task_commander VALUES(?,1,1)", [(d,) for d in devices])
        assert _control_capacity(db, devices)["required_points"] == 200
        assert db.execute(
            "SELECT max_batch_size,max_concurrency FROM serv_commander"
        ).fetchone() == (200, expected)


def test_local_active_control_binding(tmp_path: Path) -> None:
    """以生成的逐机投递关系验证远方使能不会被厂商识别成就地有功控制。"""
    from contextlib import closing

    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as pb
    from core.application.runtime_config_model import ConfigSource
    from data_generator.application.physical_engine import PhysicalEngine
    from data_generator.application.settings import generator_settings
    from data_generator.infrastructure.runtime_config import generator_plan, generator_shared_domain
    from scripts.deployment.station_bundle import _validate_g1, build

    build(tmp_path / "bundle", count=3, simulate_remote=True)
    folder = tmp_path / "bundle" / "candidate" / "dcems"
    path = folder / "configuration.sqlite3"
    cfg = ConfigurationReader(path).get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    source = ConfigSource(cfg.config_hash, cfg)
    plan = generator_plan(source)
    settings = generator_settings(plan, generator_shared_domain(source, plan))
    engine = PhysicalEngine(next(iter(settings.scenarios.values())))
    with closing(sqlite3.connect(path)) as db:
        points = {
            (entry["source_device_id"], entry["variable_id"]): entry["source_point_id"]
            for (raw,) in db.execute(
                "SELECT target_mappings FROM task_delivery WHERE enabled AND sink_id LIKE 'g1-WTG%'"
            )
            for entry in json.loads(raw)
        }
        devices = ("WTG_SIM01", "WTG_SIM02", "WTG_SIM03")
        for step, (remote, mode) in enumerate(((True, 1), (False, 1), (False, 2), (True, 1)), 1):
            for device in devices:
                engine.set_inputs(
                    device, {"remote_control_enabled": float(remote), "control_mode": float(mode)}
                )
            frame = engine.advance(0.05, step)
            for device in devices:
                assert frame[device, "wtg_p_enabled"] is (mode == 1)
                assert frame[device, points[device, "emsLocalOnOff"]] is (not remote)
                local = points[device, "emsLocalActPowerEnableState"]
                assert frame[device, local] is (not remote and mode == 1)
        db.execute("CREATE TEMP TABLE task_delivery AS SELECT * FROM main.task_delivery")
        db.execute(
            "UPDATE task_delivery SET target_mappings=replace(target_mappings,?,?) "
            "WHERE sink_id='g1-WTG_SIM02'",
            ("wtg_local_active_enabled", "wtg_p_enabled"),
        )
        with pytest.raises(ValueError, match="invalid G1 input"):
            _validate_g1(db, json.loads((folder / "data.json").read_text()))


@pytest.mark.parametrize("remote", [False, True])
def test_station_dispatch_semantics(tmp_path: Path, remote: bool) -> None:
    """十机装配后只给 G1 绝对惯量目标增加连续资格，模式、闭锁与脉冲保持持久受理。"""
    from commander.assembly import build_commander
    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as cfg
    from core.infrastructure.runtime_config import CurrentRuntimeConfig
    from scripts.deployment.station_bundle import build

    folder = tmp_path / "station"
    build(folder, count=10, simulate_remote=remote)
    for mode in ("dcems", "em"):
        path = folder / "candidate" / mode / "configuration.sqlite3"
        dto = ConfigurationReader(path).get_runtime_config(cfg.SERVICE_COMMANDER, "commander-main")
        _, manager = build_commander(CurrentRuntimeConfig(dto.config_hash, dto))
        expected = {"sim_active_power_setpoint__wtg_sim", "sim_reactive_power_setpoint__wtg_sim"}
        if remote and mode == "dcems":
            expected.add("wtg_inertia_target")
        assert manager.start().continuous_outputs == {
            (f"WTG_SIM{i:02d}", point) for i in range(1, 11) for point in expected
        }
        for task in dto.commander.tasks:
            if task.effective_enabled and remote:
                for point in (
                    "wtg_start_pulse",
                    "wtg_stop_pulse",
                    "wtg_inertia_mode",
                    "wtg_reactive_blocked",
                ):
                    assert task.control_points[point] == "discrete"


@pytest.mark.asyncio
async def test_substation_ads_input(tmp_path: Path) -> None:
    from unittest.mock import AsyncMock

    from collector.infrastructure.runtime_config import collector_plan
    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as cfg
    from core.application.runtime_config_model import ConfigSource
    from core.application.settings import ADSLocalConfig
    from core.domain import ConnectionEndpoint
    from core.infrastructure.protocol.ads import ADSDriver
    from industrial_gateway.application.variable_store import VariableStore
    from industrial_gateway.infrastructure.adapters.inbound.ads.server import DeviceAdsServer
    from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
    from scripts.deployment.station_bundle import build

    root = tmp_path / "plant"
    build(root, count=1, simulate_remote=True, ads_substation=True)
    for scene in ("dcems", "em"):
        reader = ConfigurationReader(root / "candidate" / scene / "configuration.sqlite3")
        resp = reader.get_runtime_config(cfg.SERVICE_GATEWAY, "gateway-g2")
        server = build_gateway_runtime(ConfigSource(resp.config_hash, resp)).servers[
            "gateway-sim:sub01"
        ]
        assert server.protocol == "ads" and server.ams_net_id and server.ams_port == 851
        assert server.settings.listen_port == 48898
        collector = collector_plan(reader.get_runtime_config(cfg.SERVICE_COLLECTOR, "collector"))
        assert sum(str(v.device.device_id) == "SUB01" for v in collector.devices) == 1
        host = "127.0.0.57"
        store = VariableStore({k: v.data_type for k, v in server.variables.items()})
        listener = DeviceAdsServer(
            host=host,
            port=48898,
            target_net_id=server.ams_net_id,
            ams_port=server.ams_port,
            variables=server.variables,
            store=store,
            on_write=AsyncMock(),
            allowed_writes=frozenset(),
        )
        (planned,) = (v for v in collector.devices if str(v.device.device_id) == "SUB01")
        driver = ADSDriver(
            ConnectionEndpoint(host, 851), planned.point_table, planned.device.protocol_options
        )
        await listener.start()
        try:
            await ADSDriver.initialize_local(ADSLocalConfig("127.0.0.1.1.1", "127.0.0.1"))
            try:
                await driver.connect()
                name = next(k for k, v in server.variables.items() if v.data_type == "float32")
                for value in (123.5, 321.25):
                    await store.update(name, value)
                    assert (await driver.read_one(name)).diagnostic(name).value == value
            finally:
                await driver.close()
                await ADSDriver.close_local()
        finally:
            await listener.stop()


def test_functional_steps(tmp_path: Path) -> None:
    from data_generator.domain.services.station import StationDispatch
    from scripts.deployment.station_bundle import build, schedule

    actual = StationDispatch(schedule(30, functional_steps=True))
    baseline = actual.values(0)
    for key, at in (
        ("central_active_target", 5),
        ("central_reactive_target", 9),
        ("storage_single_enabled", 13),
    ):
        assert actual.values(at)[key] != baseline[key]
        assert actual.values(at + 2)[key] == baseline[key]
    assert actual.values(25) == actual.values(49.99)
    assert actual.values(25)["agc_target"] != baseline["agc_target"]
    assert actual.values(50) == baseline
    assert StationDispatch(schedule(30)).values(25) == baseline
    with pytest.raises(ValueError, match="独立功能"):
        build(tmp_path / "bad", count=2, functional_steps=True)
    build(
        tmp_path / "good",
        count=30,
        simulate_remote=True,
        ads_substation=True,
        functional_steps=True,
    )
    for mode in ("dcems", "em"):
        root = tmp_path / "good" / "candidate" / mode
        assert json.loads((root / "manifest.json").read_text())["functional_steps"]
        with sqlite3.connect(root / "configuration.sqlite3") as db:
            (blob,) = db.execute(
                "SELECT model_parameters FROM task_data_generator WHERE enabled=1"
            ).fetchone()
        (steps,) = [
            item["parameters"]["dispatch_steps"]
            for item in json.loads(blob)["models"].values()
            if "dispatch_steps" in item["parameters"]
        ]
        assert steps == schedule(30, functional_steps=True)
