"""为十机 AGC/AVC 真实联测生成隔离配置和 DCEMS 实例模板。

只复制设备实例、G1/G2 Task、Commander Route 与 Sink Target，不复制
点表定义。所有风机均采用相同 Modbus 寄存器契约；每台独立模型状态。
源 Seed 和 Vendor 默认 data.json 始终保持不变。
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sqlite3
import stat
import tempfile
from pathlib import Path
from typing import Any

from scripts.deployment.align_standard_seed import validate_standard_seed

_ROOT = Path(__file__).resolve().parents[2]
_COUNT = 10
_SCENARIO = "data-generator:control-10"
_G1_PORT = 15021
_G2_PORT = 15400


def _get(db: sqlite3.Connection, table: str, where: str, value: str) -> dict[str, Any]:
    rows = db.execute(f"SELECT * FROM {table} WHERE {where}=?", (value,)).fetchall()
    if len(rows) != 1:
        raise ValueError(f"required unique source config not found: {table} {value}")
    return dict(rows[0])


def _add(db: sqlite3.Connection, table: str, row: dict[str, Any]) -> None:
    columns = ",".join(f'"{key}"' for key in row)
    variables = ",".join("?" for _ in row)
    db.execute(f"INSERT INTO {table} ({columns}) VALUES ({variables})", tuple(row.values()))


def _object(value: object) -> dict[str, Any]:
    result = json.loads(str(value))
    if not isinstance(result, dict):
        raise ValueError("expected Configuration JSON object")
    return result


def _database(db: sqlite3.Connection) -> None:
    """以既有一机可工作实例为权威来源，派生十套真实链路。"""
    model = _get(db, "inst_device", "id", "WTG_SIM01")
    device_ext = _get(db, "inst_dev_ext_modbus", "device_id", "WTG_SIM01")
    g1 = _get(db, "task_gateway", "id", "gateway:gw-g1-wtg")
    g2 = _get(db, "task_gateway", "id", "gateway-sim:gw-wtg-sim01")
    cmd = _get(db, "task_commander", "device_id", "WTG_SIM01")
    target = _get(db, "inst_sink", "id", "gateway_view")
    target_ext = _get(db, "inst_sink_ext_gateway", "sink_id", "gateway_view")
    delivery = _get(db, "task_delivery", "id", "gateway_meter_sim")
    base = _get(db, "task_data_generator", "id", "data-generator-sim:wind-plant-physical")
    baseline = _object(base["scenario"])
    parameters = _object(base["model_parameters"])
    wtg_source = next(
        (item for item in baseline.get("devices", []) if item.get("device_id") == "WTG_SIM01"),
        None,
    )
    if not isinstance(wtg_source, dict) or not isinstance(wtg_source.get("points"), list):
        raise ValueError("source WTG must define authentic physical output points")
    models = parameters.get("models")
    if not isinstance(models, dict):
        raise ValueError("source models are missing")
    original = models.get("wtg_sim_physical")
    if not isinstance(original, dict) or original.get("device_kind") != "wtg":
        raise ValueError("source wind-turbine physics are missing")
    physical = copy.deepcopy(original)
    physical["controller_mode"] = "local"
    if model["model_id"] != "wtg_sim_physical" or model["farm_id"] != "simulation":
        raise ValueError("standard simulation model/farm identity has drifted")
    if not g1["enabled"] or not g2["enabled"] or not cmd["enabled"]:
        raise ValueError("reference G1/G2/Commander Task must be enabled")
    if target["target_type"] != "gateway":
        raise ValueError("reference Sink target is not an authenticated Gateway")
    if device_ext.get("word_order") != "big_endian":
        raise ValueError("DCEMS control must use the tested big-endian contract")

    scenario: dict[str, Any] = {
        "version": "1.0.0",
        "description": "Ten independent G1/G2/Commander wind-turbine control chains",
        "source": {"kind": "simulation", "interval_seconds": 0.1, "seed": 41},
        "weather": baseline["weather"],
        "devices": [],
        "gateways": [],
    }

    # The old G1 15021 listener must not race the new DCEMS first turbine.
    # UNIQUE(gateway_id,listen_host,listen_port) 不受 enabled 影响：旧行改绑
    # 空闲端口让出 15021 槽位，同时保留行本身以免孤儿化 sink 扩展引用。
    db.execute(
        "UPDATE task_gateway SET enabled=0, listen_port=15099 WHERE id=?", (g1["id"],)
    )
    db.execute("UPDATE task_delivery SET enabled=0 WHERE id=?", (delivery["id"],))
    for index in range(1, _COUNT + 1):
        device_id = f"WTG_CTRL{index:03d}"
        g1_id = f"gateway:control-g1:{index:03d}"
        g2_id = f"gateway:control-g2:{index:03d}"
        sink_id = f"gateway_ctrl_{index:03d}"
        row = dict(model)
        row.update(
            id=device_id,
            name=f"Control WTG {index:03d}",
            port=_G2_PORT + index - 1,
            description="Separate E2E physical wind turbine instance",
        )
        _add(db, "inst_device", row)

        ext = dict(device_ext)
        ext["device_id"] = device_id
        _add(db, "inst_dev_ext_modbus", ext)

        source_g2 = dict(g2)
        source_g2.update(
            id=g2_id,
            device_id=device_id,
            listen_port=_G2_PORT + index - 1,
            description="Independent G2 simulation control execution",
        )
        simulation = _object(source_g2["control"])
        if not simulation.get("enabled"):
            raise ValueError("reference G2 simulation control not configured")
        simulation["simulation"]["scenario_id"] = _SCENARIO
        source_g2["control"] = json.dumps(simulation, separators=(",", ":"))
        _add(db, "task_gateway", source_g2)

        source_g1 = dict(g1)
        source_g1.update(
            id=g1_id,
            device_id=device_id,
            listen_port=_G1_PORT + index - 1,
            description="Independent DCEMS G1 Modbus control and feedback",
        )
        source_g1["control"] = json.dumps(_object(source_g1["control"]), separators=(",", ":"))
        _add(db, "task_gateway", source_g1)

        command = dict(cmd)
        command.update(
            id=f"commander:control:{index:03d}",
            device_id=device_id,
            gateway_task_id=g2_id,
            description="G1->Commander->G2 real physical input",
        )
        _add(db, "task_commander", command)

        sink = dict(target)
        sink.update(id=sink_id, description=f"DCEMS unit {index:03d} Gateway G1 output")
        _add(db, "inst_sink", sink)
        extension = dict(target_ext)
        extension.update(sink_id=sink_id, gateway_id=g1_id)
        _add(db, "inst_sink_ext_gateway", extension)

        route = dict(delivery)
        route.update(
            id=f"gateway_control_{index:03d}",
            sink_id=sink_id,
            description="Physical WTG power into its unique G1 Modbus registers",
        )
        route["target_mappings"] = json.dumps(
            [
                {
                    "source_device_id": device_id,
                    "source_point_id": "sim_active_power__wtg_sim",
                    "variable_id": "emsPowAct",
                    "conversion": "w_to_kw",
                }
            ],
            separators=(",", ":"),
        )
        _add(db, "task_delivery", route)

        device = copy.deepcopy(wtg_source)
        device.update(device_id=device_id, controller_mode="local")
        scenario["devices"].append(device)
        scenario["gateways"].append(
            {
                "device_id": device_id,
                "gateway_id": g2_id,
                "variable_mapping_policy": "point_name",
            }
        )

    task = dict(base)
    task.update(
        id=_SCENARIO,
        scenario=json.dumps(scenario, separators=(",", ":")),
        model_parameters=json.dumps(
            {"models": {"wtg_sim_physical": physical}}, separators=(",", ":")
        ),
        description="Ten-device independent physical DCEMS control supply",
    )
    _add(db, "task_data_generator", task)
    db.execute("UPDATE serv_data_generator SET output_max_inflight=32 WHERE id='data-generator'")
    db.execute(
        "UPDATE serv_gateway SET max_active_rpcs=128 WHERE id IN ('gateway-g1','gateway-g2')"
    )
    if (
        db.execute(
            "SELECT COUNT(*) FROM task_commander WHERE id LIKE 'commander:control:%'"
        ).fetchone()[0]
        != _COUNT
    ):
        raise ValueError("control device routes are incomplete")


def _vendor_data(source: Path) -> dict[str, Any]:
    data = json.loads(source.read_text(encoding="utf-8"))
    devices = data["devices"]
    servers = data["edgeServers"]
    if len(devices) != 1 or len(servers) != 1 or len(data["edgeaddrset"]) != 49:
        raise ValueError("frozen DCEMS instance and point catalog has drifted")
    first = devices[0]
    endpoint = servers[0]
    result = copy.deepcopy(data)
    result["devices"] = []
    result["edgeServers"] = []
    for index in range(1, _COUNT + 1):
        unit = copy.deepcopy(first)
        unit.update(
            id=None,
            deviceId=f"d{10000 + index}",
            deviceName=f"d{10000 + index}",
            serverId=index,
            lineNo=index,
        )
        server = copy.deepcopy(endpoint)
        server.update(
            id=None,
            serverName=f"PLC{index}",
            serverIp1="gateway-g1",
            port1=_G1_PORT + index - 1,
            serverIp2=None,
            port2=None,
        )
        result["devices"].append(unit)
        result["edgeServers"].append(server)
    if result["edgeaddrset"] != data["edgeaddrset"]:
        raise ValueError("fixed vendor Modbus addresses must not be modified")
    return result


def create(source: Path, output: Path, vendor_source: Path, vendor_output: Path) -> None:
    """一次生成全套隔离测试供给，不写入默认 Seed 或 Vendor 原文件。"""
    source, vendor_source = source.resolve(strict=True), vendor_source.resolve(strict=True)
    output, vendor_output = output.absolute(), vendor_output.absolute()
    for candidate in (output, vendor_output):
        if candidate.exists() or candidate.is_symlink() or candidate in {source, vendor_source}:
            raise ValueError("test outputs must be new, isolated files")
        if not candidate.parent.is_dir() or candidate.parent.is_symlink():
            raise ValueError("test output parent must be an existing real directory")
    validate_standard_seed(source)
    data = _vendor_data(vendor_source)
    with tempfile.TemporaryDirectory(prefix=".e2e-control-", dir=output.parent) as temp:
        db_path = Path(temp) / "control.sqlite3"
        with (
            sqlite3.connect(f"file:{source}?mode=ro", uri=True) as input_db,
            sqlite3.connect(db_path) as new_db,
        ):
            input_db.backup(new_db)
        with sqlite3.connect(db_path) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:
                _database(db)
                if db.execute("PRAGMA foreign_key_check").fetchall():
                    raise ValueError("test control configuration has FK violations")
                db.commit()
            except BaseException:
                db.rollback()
                raise
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("test control configuration has failed integrity_check")
        validate_standard_seed(db_path)
        vendor_path = Path(temp) / "dcems-data.json"
        vendor_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.chmod(db_path, stat.S_IMODE(source.stat().st_mode))
        os.chmod(vendor_path, 0o600)
        try:
            os.replace(db_path, output)
            os.replace(vendor_path, vendor_output)
        except OSError:
            output.unlink(missing_ok=True)
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=_ROOT / "deploy/windhub_configuration.sqlite3",
    )
    parser.add_argument(
        "--vendor-source",
        type=Path,
        default=_ROOT / "third_party/dc-ems/app/server/data.json",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--vendor-output", type=Path, required=True)
    args = parser.parse_args()
    create(args.source, args.output, args.vendor_source, args.vendor_output)
    print(
        f"Isolated control E2E supply: {_COUNT} physical WTG, "
        f"{_COUNT} G1/G2/Commander routes and DCEMS units"
    )


if __name__ == "__main__":
    main()
