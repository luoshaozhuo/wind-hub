"""从发行种子独占创建 DCEMS 和 EM 两个三协议功能联验副本。"""

import argparse
import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from configuration_service.infrastructure.persistence.energy_runtime import assemble_energy_manager
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from contracts import energy_manager_config_pb2 as em
from contracts import energy_manager_pb2 as control
from tests.support.joint_runtime import check_listeners
from tests.support.prepare_control_e2e_supply import vendor_data

_ROOT = Path(__file__).resolve().parents[2]
_PHYSICAL = "data-generator-sim:wind-plant-physical"
_TWINS = {"ads": "WTG_ADS_SIM", "iec104": "WTG_I104_SIM"}
_MANAGER = "energy-manager-main"


def _work_modes(db: sqlite3.Connection) -> None:
    """三种原生协议均从风机运行状态生成 G1 工作模式，保留历史点表。"""
    from tests.support.simulation_tasks import publish_simulation

    point = "dcems_work_mode"
    db.execute(
        "INSERT INTO pt_business_point VALUES (?, 'int32','none','DCEMS 工作模式')", (point,)
    )
    db.execute("INSERT INTO meta_protocol_datatype VALUES ('ads','int32',4,'DINT')")
    tables = (
        ("modbus", "wtg_sim", "modbus_wtg_sim"),
        ("ads", "int_ads_twin", "int_ads_twin"),
        ("iec104", "int_i104_twin", "int_i104_twin"),
    )
    for protocol, group, _ in tables:
        db.execute(
            """INSERT INTO pt_point VALUES (?,?,?,'int32',?,'none',1,0,'DCEMS 工作模式')""",
            (point, group, protocol, point),
        )
        db.execute("INSERT INTO pt_point_group VALUES (?,?,'all')", (point, group))
        db.execute("INSERT INTO pt_point_group VALUES (?,?,'acquisition')", (point, group))
    db.execute("INSERT INTO pt_point_ext_modbus VALUES (?,'wtg_sim','input',60,2,1)", (point,))
    db.execute("INSERT INTO pt_point_ext_ads VALUES (?,'int_ads_twin',?,NULL,NULL)", (point, point))
    db.execute(
        """INSERT INTO pt_point_ext_iec104 VALUES
               (?,'int_i104_twin',1,1020,'M_ME_NB_1',NULL,NULL)""",
        (point,),
    )
    for _, group, table in tables:
        db.execute("INSERT INTO pt_member VALUES (?,?,?)", (table, point, group))
    (raw,) = db.execute(
        "SELECT scenario FROM task_data_generator WHERE id=?", (_PHYSICAL,)
    ).fetchone()
    scenario = json.loads(raw)
    for gateway in scenario["gateways"]:
        if (
            gateway["device_id"] in {"WTG_SIM01", *_TWINS.values()}
            and "variable_mapping" in gateway
        ):
            gateway["variable_mapping"][point] = point
    for dev in scenario["devices"]:
        if dev["device_id"] in {"WTG_SIM01", *_TWINS.values()}:
            dev["points"].append({"point_id": point, "variable_id": point})
    db.execute(
        "UPDATE task_data_generator SET scenario=? WHERE id=?", (json.dumps(scenario), _PHYSICAL)
    )
    publish_simulation(db, work_mode=True)


def _frequency_modes(db: sqlite3.Connection, internal: str) -> None:
    """隔离仿真使用显式试验参数。未选择扰动时沿用外部绝对功率目标。"""
    if internal:
        binding = em.EnergyPointBinding.FromString(
            db.execute(
                "SELECT options FROM serv_energy_manager_point WHERE id='em-farm_p_meas'"
            ).fetchone()[0]
        )
        binding.point_role = "f_meas"
        binding.unit = "hertz"
        binding.business_point_id = "grid_frequency"
        binding.redis_key = binding.redis_key.rsplit(":", 1)[0] + ":grid_frequency_2"
        db.execute(
            "INSERT INTO serv_energy_manager_point "
            "VALUES('em-farm_f_meas',?,'FARM',NULL,'f_meas','P',?)",
            (_MANAGER, binding.SerializeToString()),
        )
    (raw,) = db.execute(
        "SELECT options FROM serv_energy_manager_mode WHERE service_id=? AND control_mode='AGC'",
        (_MANAGER,),
    ).fetchone()
    policies = db.execute(
        "SELECT direction,options FROM serv_energy_manager_policy "
        "WHERE service_id=? AND control_mode='AGC' AND channel='P'",
        (_MANAGER,),
    ).fetchall()
    if sorted(row[0] for row in policies) != ["DOWN", "UP"]:
        raise ValueError("incomplete frequency allocation policies")
    for name, code in (("PFR", control.CONTROL_MODE_PFR), ("INR", control.CONTROL_MODE_INR)):
        mode = em.EnergyControlModeOptions.FromString(raw)
        mode.mode = code
        if name.lower() == internal:
            mode.target_source = em.ENERGY_TARGET_SOURCE_INTERNAL
            mode.filter.activation_threshold = 0.1
            mode.filter.release_threshold = 0.04
            if name == "PFR":
                mode.target_kind = "increment"
                mode.internal_reference_frequency_hz = 50.0
                mode.internal_droop_kw_per_hz = 1000.0
                mode.filter.deadband = 0.02
                mode.pfr_target_mode = 1
            else:
                mode.target_kind = "rocof"
                mode.inr_baseline_mode = "event_locked"
                mode.k_j = 500.0
        db.execute(
            "INSERT INTO serv_energy_manager_mode VALUES(?,?,?)",
            (_MANAGER, name, mode.SerializeToString()),
        )
        for direction, payload in policies:
            policy = em.EnergyAllocationPolicyOptions.FromString(payload)
            policy.control_mode = code
            db.execute(
                "INSERT INTO serv_energy_manager_policy VALUES(?,?,'P',?,?)",
                (_MANAGER, name, direction, policy.SerializeToString()),
            )
    db.row_factory = sqlite3.Row
    assemble_energy_manager(db, _MANAGER)
    db.row_factory = None


def prepare(output: Path, *, manager: bool, internal: str = "") -> None:
    """只创建一个新场景。部署前检查各服务能读取同一配置快照。"""
    if internal and (not manager or internal not in {"pfr", "inr"}):
        raise ValueError("频率扰动需要独立的有序 EM 场景")
    output.mkdir(mode=0o700)
    target = output / "configuration.sqlite3"
    vendor = _ROOT / "third_party/dc-ems/app/server/data.json"
    source = _ROOT / "tests/fixtures/worlds" / ("em.sqlite3" if manager else "dcems.sqlite3")
    with target.open("xb") as f:
        f.write(source.read_bytes())
    target.chmod(0o600)
    with closing(sqlite3.connect(target)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        # 原始场景库只读，场景副本统一绑定同设备的 Storage 业务历史。
        db.execute(
            "UPDATE task_evaluation SET kafka_delivery_id="
            "replace(kafka_delivery_id,'evaluation_sim-','business_history_sim-') "
            "WHERE kafka_delivery_id GLOB 'evaluation_sim-*'"
        )
        db.execute(
            "UPDATE task_delivery SET enabled=0,retired=1 "
            "WHERE NOT retired AND id GLOB 'evaluation_sim-*'"
        )
        if manager:
            _frequency_modes(db, internal)
        if len(check_listeners(db, "gateway-g2", ["192.168.40.10"])) != 7:
            raise ValueError("invalid G2 supply")
        if not manager:
            _work_modes(db)
            catalog = vendor_data(vendor, count=3)
            check_listeners(db, "gateway-g1", ["192.168.50.10"])
            inventory = []
            for index, (name, server, device) in enumerate(
                zip(
                    ("MODBUS", "IEC104", "ADS"),
                    catalog["edgeServers"],
                    catalog["devices"],
                    strict=True,
                ),
                1,
            ):
                if (
                    server["serverIp1"] != "gateway-g1"
                    or server["serverIp2"] is not None
                    or server["port2"] is not None
                    or device["serverId"] != index
                    or device["deviceId"] != f"d{10000+index}"
                ):
                    raise ValueError("DCEMS simulation identity mismatch")
                endpoint = db.execute(
                    """SELECT listen_port FROM task_gateway WHERE enabled=1
                    AND gateway_id='gateway-g1' AND device_id=?""",
                    ("DCEMS_G1_" + name,),
                ).fetchone()
                if not endpoint or server["port1"] != endpoint[0]:
                    raise ValueError("DCEMS endpoint mismatch")
                inventory.append(
                    {
                        "vendor_device": device["deviceId"],
                        "gateway": "gateway-g1",
                        "port": server["port1"],
                        "gateway_device": "DCEMS_G1_" + name,
                        "simulated_device": "WTG_SIM01"
                        if name == "MODBUS"
                        else _TWINS[name.lower()],
                    }
                )
            (output / "data.json").write_text(
                json.dumps(catalog, ensure_ascii=False), encoding="utf-8"
            )
        if (
            db.execute("PRAGMA foreign_key_check").fetchone()
            or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
        ):
            raise ValueError("invalid functional configuration")
    reader = ConfigurationReader(target)
    services = [
        (pb.SERVICE_COLLECTOR, "collector"),
        (pb.SERVICE_GATEWAY, "gateway-g2"),
        (pb.SERVICE_COMMANDER, "commander-main"),
        (pb.SERVICE_DATA_GENERATOR, "data-generator"),
        (pb.SERVICE_STORAGE, "storage-main"),
        (pb.SERVICE_SINK, "sink-main"),
        (pb.SERVICE_ENERGY_EVALUATOR, "ee-main"),
        (pb.SERVICE_ENERGY_MANAGER, _MANAGER) if manager else (pb.SERVICE_GATEWAY, "gateway-g1"),
    ]
    hashes = {reader.get_runtime_config(kind, name).config_hash for kind, name in services}
    if len(hashes) != 1 or not all(hashes):
        raise ValueError("mixed runtime snapshots")
    # 仅输出路径模板。以独立只读挂载供给，禁止把 Token 写进测试目录或报告。
    roles = {
        "query": (
            "GetServiceInfo",
            "GetCapabilities",
            "GetServiceStatus",
            "GetTaskState",
            "GetStatistics",
            "ListEvents",
            "GetEvent",
            "GetOperation",
            "ListOperations",
        ),
        "config": ("GetConfig",),
        "task": ("SetTaskState",),
        "replay": ("StartReplay",),
        "delete": ("DeleteResults",),
    }
    binding = {
        "id": "ee-main",
        "service": "energy_evaluator",
        "endpoint": "energy-evaluator:50062",
        "private_network": True,
        "credentials": {
            method: f"/run/windhub/ee-{role}"
            for role, methods in roles.items()
            for method in methods
        },
    }
    (output / "web-ee-binding.json").write_text(
        json.dumps(binding, indent=2) + "\n", encoding="utf-8"
    )
    version = hashes.pop()
    (output / "config_hash.txt").write_text(version + "\n", encoding="ascii")
    if not manager:
        # 只声明模拟目标及输入摘要，不代替管理员授权或实际设备核实。
        scope = {
            "farm": "simulation",
            "simulation_only": True,
            "config_hash": version,
            "catalog_sha256": sha256((output / "data.json").read_bytes()).hexdigest(),
            "targets": inventory,
        }
        (output / "dcems-scope.json").write_text(
            json.dumps(scope, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=("dcems", "em"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--internal-frequency", choices=("pfr", "inr"), default="")
    args = parser.parse_args()
    prepare(
        args.output,
        manager=args.scenario == "em",
        internal=args.internal_frequency,
    )
