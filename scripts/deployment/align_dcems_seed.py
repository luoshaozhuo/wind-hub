"""DCEMS 固定 Modbus 点表目录及 G1 测量/控制映射的原子收敛工具。

不生成虚假风机实例或现场网络配置；固定当前 G1 Task 的真实业务映射。
设备实例的生命周期仍由 Configuration 正式资源配置管理。
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import stat
import tempfile
from pathlib import Path
from typing import Any

from scripts.deployment.align_standard_seed import validate_standard_seed

_ROOT = Path(__file__).resolve().parents[2]
_SET_ID = "dcems_g1"
_TABLE_NAME = "modbus"
_GROUP = "all"
_DATATYPES = {"F": ("float32", 2), "I": ("int32", 2), "B": ("bool", 1)}
_AREAS = {"0": "coil", "1": "discrete_input", "3": "input", "4": "holding"}


def _contract(data_path: Path) -> tuple[tuple[str, str, str, int, int, int], ...]:
    """按 DCEMS 的单一权威 JSON 解析固定的 Modbus 地址和数据类型。"""
    data: dict[str, Any] = json.loads(data_path.read_text(encoding="utf-8"))
    servers = data["edgeServers"]
    devices = data["devices"]
    if not servers or len(servers) != len(devices):
        raise ValueError("DCEMS Device and EdgeServer counts must match")
    if any(server["serverType"] != "MODBUSTCP" for server in servers):
        raise ValueError("DCEMS external protocol must be Modbus TCP")
    if any(server["serverIp1"] != "gateway-g1" for server in servers):
        raise ValueError("DCEMS industrial endpoint must be gateway-g1")
    ports = [server["port1"] for server in servers]
    if any(type(port) is not int or not 1 <= port <= 65535 for port in ports):
        raise ValueError("invalid DCEMS Gateway Modbus listen port")
    if len(set(ports)) != len(ports):
        raise ValueError("DCEMS Gateway Modbus listen ports must be unique")
    ids = [device["deviceId"] for device in devices]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate DCEMS turbine instance identity")
    if any(device["serverId"] != index for index, device in enumerate(devices, 1)):
        raise ValueError("DCEMS device-to-EdgeServer binding is inconsistent")
    if data["syncdata"] or any(
        row["groupName"] == "sync" and row["itemName"] == "redisCon" for row in data["sysconfig"]
    ):
        raise ValueError("DCEMS must not retain a SCADA Redis business path")

    points: list[tuple[str, str, str, int, int, int]] = []
    identities: set[str] = set()
    addresses: set[tuple[int, str, int]] = set()
    for item in data["edgeaddrset"]:
        name = item["varPath"]
        if not isinstance(name, str) or not name or name in identities:
            raise ValueError(f"duplicate/invalid DCEMS variable: {name!r}")
        identities.add(name)
        raw_dtype, count = _DATATYPES[item["dataType"]]
        slave, kind, address = item["addr"].split(".")
        area = _AREAS[kind]
        if (area in {"coil", "discrete_input"}) != (raw_dtype == "bool"):
            raise ValueError(f"invalid DCEMS Modbus bit/numeric mapping: {name}")
        slave_id = int(slave)
        offset = int(address)
        if not 1 <= slave_id <= 247 or not 0 <= offset <= 65536 - count:
            raise ValueError(f"DCEMS register address out of range: {name}")
        if item.get("isCtrl") and area not in {"coil", "holding"}:
            raise ValueError(f"DCEMS control point is not writable: {name}")
        if raw_dtype != "bool" and item.get("highBit") != 0:
            raise ValueError(f"DCEMS numeric word order must be big-endian: {name}")
        for register in range(offset, offset + count):
            address_key = (slave_id, area, register)
            if address_key in addresses:
                raise ValueError(f"DCEMS Gateway register address collision: {name}")
            addresses.add(address_key)
        points.append((name, raw_dtype, area, offset, count, slave_id))
    if len(points) != 49:
        raise ValueError(f"DCEMS upstream frozen mapping requires 49 points, got {len(points)}")
    return tuple(points)


def _same_row(
    db: sqlite3.Connection, query: str, args: tuple[Any, ...], expected: tuple[Any, ...]
) -> None:
    actual = db.execute(query, args).fetchone()
    if actual != expected:
        raise ValueError(f"DCEMS Modbus contract drift: {args!r}: {actual!r} != {expected!r}")


def _verify(db: sqlite3.Connection, specs: tuple[tuple[str, str, str, int, int, int], ...]) -> None:
    if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
        raise ValueError("invalid standard SQLite database")
    if db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("DCEMS Modbus catalog has foreign-key violations")
    _same_row(
        db,
        "SELECT id,name FROM pt_set WHERE id=?",
        (_SET_ID,),
        (_SET_ID, _SET_ID),
    )
    if db.execute("SELECT COUNT(*) FROM pt_point WHERE set_id=?", (_SET_ID,)).fetchone()[0] != len(
        specs
    ):
        raise ValueError("DCEMS Modbus PointSet is incomplete or contains extra points")
    delivery = db.execute(
        "SELECT target_mappings FROM task_delivery "
        "WHERE id='gateway_meter_sim-wtg_sim_physical-acq'"
    ).fetchone()
    control = db.execute("SELECT control FROM task_gateway WHERE id='gateway:gw-g1-wtg'").fetchone()
    if delivery is None or control is None:
        raise ValueError("G1 task or delivery missing")
    outgoing = json.loads(delivery[0])
    incoming = json.loads(control[0])
    if not any(
        row.get("variable_id") == "emsPowAct"
        and row.get("source_device_id") == "WTG_SIM01"
        and row.get("source_point_id") == "sim_active_power__wtg_sim"
        and row.get("conversion") == "w_to_kw"
        for row in outgoing
    ):
        raise ValueError("G1 DCEMS active-power measurement is not connected")
    if not any(
        row.get("variable_id") == "ctrlActPow"
        and row.get("target_point_id") == "sim_active_power_setpoint__wtg_sim"
        and row.get("value_scale") == 1000.0
        for row in incoming.get("mappings", [])
    ):
        raise ValueError("G1 DCEMS active-power control is not connected")
    expected_dg = _service_endpoint(db, "serv_data_generator", "data-generator")
    expected_commander = _service_endpoint(db, "serv_commander", "commander-main")
    for task_id in _D10_CONTROL_TASKS:
        row = db.execute("SELECT control FROM task_gateway WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"required D10 control task is missing: {task_id}")
        control = json.loads(row[0])
        if not isinstance(control, dict):
            raise ValueError(f"invalid D10 Task control: {task_id}")
        simulation, target = _control_endpoints(control, task_id=task_id)
        if simulation.get("endpoint") != expected_dg:
            raise ValueError(f"stale DG simulation management endpoint in {task_id}")
        if target.get("endpoint") != expected_commander:
            raise ValueError(f"stale Commander management endpoint in {task_id}")
    for name, dtype, area, addr, count, slave in specs:
        _same_row(
            db,
            "SELECT protocol,raw_dtype,business_point_name,raw_unit,scale,offset "
            "FROM pt_point WHERE name=? AND set_id=?",
            (name, _SET_ID),
            ("modbus", dtype, f"dcems_{name}", "none", 1.0, 0.0),
        )
        _same_row(
            db,
            "SELECT register_type,address,count,slave_id FROM pt_point_ext_modbus "
            "WHERE point_name=? AND point_set_id=?",
            (name, _SET_ID),
            (area, addr, count, slave),
        )
        members = set(
            db.execute(
                "SELECT table_name FROM pt_member WHERE point_name=? AND point_set_id=?",
                (name, _SET_ID),
            ).fetchall()
        )
        if members != {("modbus",), ("modbus_wtg_sim",)}:
            raise ValueError(f"DCEMS point is not bound to the current G1 model: {name}")
        _same_row(
            db,
            'SELECT "group" FROM pt_point_group WHERE point_name=? AND point_set_id=? '
            'AND "group"=?',
            (name, _SET_ID, _GROUP),
            (_GROUP,),
        )


def _insert(
    db: sqlite3.Connection, table: str, columns: tuple[str, ...], values: tuple[Any, ...]
) -> int:
    keys = {
        "meta_protocol_datatype": ("protocol", "raw_dtype"),
        "pt_set": ("id",),
        "pt_business_point": ("name",),
        "pt_point": ("name", "set_id"),
        "pt_point_ext_modbus": ("point_name", "point_set_id"),
        "pt_point_group": ("point_name", "point_set_id", "group"),
        "pt_member": ("table_name", "point_name", "point_set_id"),
    }[table]
    record = dict(zip(columns, values, strict=True))
    where = " AND ".join(f'"{key}"=?' for key in keys)
    if (
        db.execute(
            f"SELECT 1 FROM {table} WHERE {where}",
            tuple(record[key] for key in keys),
        ).fetchone()
        is not None
    ):
        return 0
    fields = ",".join(f'"{name}"' for name in columns)
    marks = ",".join("?" for _ in columns)
    db.execute(f"INSERT INTO {table}({fields}) VALUES ({marks})", values)
    return 1


def _service_endpoint(db: sqlite3.Connection, table: str, service_id: str) -> str:
    """从冻结服务记录取得 Bridge 管理端点，不读取过时的 Task 副本。"""
    if table not in {"serv_data_generator", "serv_commander"}:
        raise ValueError("invalid management service table")
    row = db.execute(f"SELECT hostname,port FROM {table} WHERE id=?", (service_id,)).fetchone()
    if (
        row is None
        or not isinstance(row[0], str)
        or not row[0].strip()
        or type(row[1]) is not int
        or not 1 <= row[1] <= 65535
    ):
        raise ValueError(f"invalid current management endpoint: {service_id}")
    return f"{row[0]}:{row[1]}"


_D10_CONTROL_TASKS = (
    "gateway:gw-g1-wtg",
    "gateway-sim:gw-wtg-sim01",
    "gateway-sim:gw-ppc-sim01",
)


def _control_endpoints(
    control: dict[str, Any], *, task_id: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """校验 D10 有效 Task 的两条管理边界，防止遗漏未验签引用。"""
    simulation = control.get("simulation")
    target = control.get("target")
    if not isinstance(simulation, dict) or not isinstance(target, dict):
        raise ValueError(f"D10 Task lacks control management bindings: {task_id}")
    if target.get("kind") != "commander":
        raise ValueError(f"D10 Task is not bound to Commander: {task_id}")
    return simulation, target


def _align_control_endpoints(db: sqlite3.Connection) -> int:
    """统一发行 D10 三条控制任务的 DG 与 Commander 目标，不涉及 PLC 工业端口。"""
    dg_endpoint = _service_endpoint(db, "serv_data_generator", "data-generator")
    commander_endpoint = _service_endpoint(db, "serv_commander", "commander-main")
    changes = 0
    for task_id in _D10_CONTROL_TASKS:
        row = db.execute("SELECT control FROM task_gateway WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"required D10 control task is missing: {task_id}")
        original = json.loads(row[0])
        if not isinstance(original, dict):
            raise ValueError(f"D10 Task control is not an object: {task_id}")
        control = json.loads(row[0])
        simulation, target = _control_endpoints(control, task_id=task_id)
        simulation["endpoint"] = dg_endpoint
        target["endpoint"] = commander_endpoint
        if control != original:
            db.execute(
                "UPDATE task_gateway SET control=? WHERE id=?",
                (json.dumps(control, ensure_ascii=False, sort_keys=True), task_id),
            )
            changes += 1
    return changes


def _wire_g1(db: sqlite3.Connection) -> int:
    """将已确认的物理有功源接入 DCEMS，并保留既有 G1 控制入口。"""
    changed = 0
    task = db.execute(
        "SELECT target_mappings FROM task_delivery "
        "WHERE id='gateway_meter_sim-wtg_sim_physical-acq'"
    ).fetchone()
    if task is None or not task[0]:
        raise ValueError("standard G1 realtime Delivery mapping is missing")
    output = json.loads(task[0])
    if not isinstance(output, list):
        raise ValueError("G1 target mappings must be a list")
    measurement = {
        "source_device_id": "WTG_SIM01",
        "source_point_id": "sim_active_power__wtg_sim",
        "variable_id": "emsPowAct",
        "conversion": "w_to_kw",
    }
    existing = [entry for entry in output if entry.get("variable_id") == "emsPowAct"]
    if existing and existing != [measurement]:
        raise ValueError("G1 has a conflicting DCEMS active-power source")
    if not existing:
        output.append(measurement)
        db.execute(
            "UPDATE task_delivery SET target_mappings=? "
            "WHERE id='gateway_meter_sim-wtg_sim_physical-acq'",
            (json.dumps(output, ensure_ascii=False),),
        )
        changed += 1

    row = db.execute("SELECT control FROM task_gateway WHERE id='gateway:gw-g1-wtg'").fetchone()
    if row is None:
        raise ValueError("standard G1 gateway task is missing")
    control = json.loads(row[0])
    if not control.get("enabled") or control.get("target", {}).get("kind") != "commander":
        raise ValueError("G1 Commander control endpoint is not enabled")
    mapping = {
        "variable_id": "ctrlActPow",
        "target_point_id": "sim_active_power_setpoint__wtg_sim",
        "value_scale": 1000.0,
    }
    original = control.get("mappings", [])
    matching = [item for item in original if item.get("variable_id") == "ctrlActPow"]
    if matching and matching != [mapping]:
        raise ValueError("G1 has a conflicting DCEMS active-power control mapping")
    if not matching:
        original.append(mapping)
        control["mappings"] = original
        db.execute(
            "UPDATE task_gateway SET control=? WHERE id='gateway:gw-g1-wtg'",
            (json.dumps(control, ensure_ascii=False),),
        )
        changed += 1
    return changed + _align_control_endpoints(db)


def _populate(
    db: sqlite3.Connection, specs: tuple[tuple[str, str, str, int, int, int], ...]
) -> int:
    changes = _insert(
        db,
        "pt_set",
        ("id", "name", "description"),
        (_SET_ID, _SET_ID, "DCEMS fixed Gateway G1 Modbus contract"),
    )
    table = db.execute("SELECT protocol FROM pt_table WHERE name=?", (_TABLE_NAME,)).fetchone()
    if table != ("modbus",):
        raise ValueError("canonical Modbus PointTable is missing or incompatible")
    if db.execute('SELECT 1 FROM pt_group WHERE "group"=?', (_GROUP,)).fetchone() is None:
        raise ValueError("canonical all PointGroup is missing")
    # DCEMS fixed contract uses Modbus coil/discrete_input bit points, which the
    # protocol stack decodes as bool. Declare the missing raw datatype instead
    # of weakening the per-point declaration check below.
    changes += _insert(
        db,
        "meta_protocol_datatype",
        ("protocol", "raw_dtype", "size", "description"),
        (
            "modbus",
            "bool",
            1,
            "原始类型属性；字节长度按原数据和通用类型宽度推导，须依据协议规范复核",
        ),
    )
    for name, dtype, area, addr, count, slave in specs:
        if (
            db.execute(
                "SELECT 1 FROM meta_protocol_datatype WHERE protocol='modbus' AND raw_dtype=?",
                (dtype,),
            ).fetchone()
            is None
        ):
            raise ValueError(f"modbus raw datatype {dtype} is not declared")
        if db.execute("SELECT 1 FROM meta_datatype WHERE dtype=?", (dtype,)).fetchone() is None:
            raise ValueError(f"business datatype {dtype} is not declared")
        changes += _insert(
            db,
            "pt_business_point",
            ("name", "dtype", "unit", "description"),
            (f"dcems_{name}", dtype, "none", f"DCEMS fixed variable {name}"),
        )
        changes += _insert(
            db,
            "pt_point",
            (
                "name",
                "set_id",
                "protocol",
                "raw_dtype",
                "business_point_name",
                "raw_unit",
                "scale",
                "offset",
                "description",
            ),
            (
                name,
                _SET_ID,
                "modbus",
                dtype,
                f"dcems_{name}",
                "none",
                1.0,
                0.0,
                "DCEMS fixed Gateway G1 register",
            ),
        )
        changes += _insert(
            db,
            "pt_point_ext_modbus",
            ("point_name", "point_set_id", "register_type", "address", "count", "slave_id"),
            (name, _SET_ID, area, addr, count, slave),
        )
        changes += _insert(
            db,
            "pt_point_group",
            ("point_name", "point_set_id", "group"),
            (name, _SET_ID, _GROUP),
        )
        changes += _insert(
            db,
            "pt_member",
            ("table_name", "point_name", "point_set_id"),
            (_TABLE_NAME, name, _SET_ID),
        )
        # The current G1 task shares the wind-turbine simulation device model.
        # Keep the normal source point table unchanged and make its G1 overlay
        # explicitly visible until G1 gains a separately modeled virtual device.
        changes += _insert(
            db,
            "pt_member",
            ("table_name", "point_name", "point_set_id"),
            ("modbus_wtg_sim", name, _SET_ID),
        )
    changes += _wire_g1(db)
    _verify(db, specs)
    return changes


def apply(source: Path, specs: tuple[tuple[str, str, str, int, int, int], ...]) -> int:
    """在独立暂存库中提交全部变更，验签通过后原子替换原 Seed。

    收敛无变更时不触碰源文件，保证重复执行的 SHA 和 revision 不变。
    """
    validate_standard_seed(source)
    source = source.resolve(strict=True)
    permissions = stat.S_IMODE(source.stat().st_mode)
    with tempfile.TemporaryDirectory(prefix=".dcems-seed-", dir=source.parent) as temp:
        target = Path(temp) / "configuration.sqlite3"
        with (
            sqlite3.connect(f"file:{source}?mode=ro", uri=True) as origin,
            sqlite3.connect(target) as output,
        ):
            origin.backup(output)
        with sqlite3.connect(target) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:
                changes = _populate(db, specs)
                db.commit()
            except BaseException:
                db.rollback()
                raise
            _verify(db, specs)
        if not changes:
            return 0
        validate_standard_seed(target)
        os.chmod(target, permissions)
        os.replace(target, source)
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, default=_ROOT / "deploy/windhub_configuration.sqlite3"
    )
    parser.add_argument(
        "--data-json",
        type=Path,
        default=_ROOT / "third_party/dc-ems/app/server/data.json",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--apply", action="store_true")
    options = parser.parse_args()
    specs = _contract(options.data_json)
    if options.apply:
        count = apply(options.source, specs)
        print(f"DCEMS Modbus catalog updated: {count} entries")
    else:
        validate_standard_seed(options.source)
        with sqlite3.connect(f"file:{options.source.resolve()}?mode=ro", uri=True) as db:
            _verify(db, specs)
        print(f"DCEMS Modbus catalog verified: {len(specs)} points")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
