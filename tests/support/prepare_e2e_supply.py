"""从标准种子生成隔离的分层归档、三出口或独立随机协议供数配置。

随机模式只为新增机组注册采集点表及分发，不启动对应的 DG、G2 或控制。
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sqlite3
import stat
import tempfile
from pathlib import Path
from typing import Any

from scripts.deployment.align_standard_seed import validate_standard_seed

_ROOT = Path(__file__).resolve().parents[2]
_COUNTS = (0, 10, 30, 100, 300)
_CHANNELS = 500
_FARM = "simulation"
_GROUP = "simulation"
_TABLE = "modbus_wtg_capacity"
_POINT_SET = "capacity_wtg"
_MODEL = "wtg_capacity"
_GATEWAY_HOST = "192.168.40.10"
_GATEWAY_PORT_START = 16000


def _row(db: sqlite3.Connection, sql: str, *args: object) -> sqlite3.Row:
    row = db.execute(sql, args).fetchone()
    if not isinstance(row, sqlite3.Row):
        raise ValueError(f"standard E2E baseline is missing required data: {sql}")
    return row


def _json(value: object) -> dict[str, Any]:
    decoded = json.loads(str(value))
    if not isinstance(decoded, dict):
        raise ValueError("expected JSON object in standard configuration")
    return decoded


def _insert(
    db: sqlite3.Connection, table: str, fields: tuple[str, ...], values: tuple[object, ...]
) -> None:
    columns = ",".join(f'"{name}"' for name in fields)
    placeholders = ",".join("?" for _ in fields)
    db.execute(f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", values)


def _levels(db: sqlite3.Connection) -> None:
    """每个真实可靠 Delivery 有独立 Durable；原 PROTOCOL 任务保持不变。"""
    source = _row(
        db, "SELECT * FROM task_delivery WHERE id='power_history_sim-wtg_sim_physical-acq'"
    )
    if (
        source["delivery_mode"] != "reliable"
        or source["data_level"] != "protocol"
        or source["sink_id"] != "history_kafka"
        or not source["enabled"]
    ):
        raise ValueError("canonical PROTOCOL Kafka Delivery is not active")
    fields = tuple(source.keys())
    for level in ("raw", "business"):
        existing = db.execute(
            "SELECT id FROM task_delivery WHERE collector_task_id=? AND data_level=? "
            "AND sink_id='history_kafka' AND delivery_mode='reliable' AND enabled=1",
            (source["collector_task_id"], level),
        ).fetchall()
        if existing:
            continue
        values = dict(source)
        values["id"] = f"power_history_{level}_sim"
        values["data_level"] = level
        values["description"] = f"E2E real {level.upper()} source through Kafka/TDengine"
        _insert(db, "task_delivery", fields, tuple(values[field] for field in fields))
    for level in ("raw", "protocol", "business"):
        if (
            db.execute(
                "SELECT COUNT(*) FROM task_delivery "
                "WHERE delivery_mode='reliable' AND enabled=1 "
                "AND data_level=? AND sink_id='history_kafka' AND collector_task_id=?",
                (level, source["collector_task_id"]),
            ).fetchone()[0]
            != 1
        ):
            raise ValueError(f"E2E {level} Kafka Delivery must be unique")


def _point_models() -> dict[str, dict[str, object]]:
    models: dict[str, dict[str, object]] = {}
    for index in range(1, _CHANNELS + 1):
        # Channel 1 is an exact physical active-power sensor for the DCEMS leg.
        derived = {
            "gain": 1.0 if index == 1 else 0.96 + index / 12500,
            "offset": 0.0 if index == 1 else index * 0.01,
            "amplitude": 0.0 if index == 1 else index * 0.2,
            "period_seconds": 3.0 + (index % 37) * 0.1,
            "phase": (index % 29) * 0.19,
        }
        if not all(math.isfinite(float(value)) for value in derived.values()):
            raise ValueError("invalid synthetic physical sensor coefficient")
        models[f"cap_sensor_{index:03d}"] = {
            "variable_id": "active_power",
            "derived": derived,
        }
    return models


def _fleet(db: sqlite3.Connection, count: int) -> None:
    """增加真实 DG/G2/Collector 实例；公共点表只生成一次。"""
    if count == 0:
        return
    if (
        db.execute(
            'SELECT 1 FROM dev_group WHERE farm_id=? AND "group"=?', (_FARM, _GROUP)
        ).fetchone()
        is None
    ):
        raise ValueError("simulation device group does not exist")
    _row(db, "SELECT id FROM serv_gateway WHERE id='gateway-g2'")
    base = _row(
        db,
        "SELECT scenario,model_parameters FROM task_data_generator "
        "WHERE id='data-generator-sim:wind-plant-physical'",
    )
    source = _json(base["scenario"])
    model_parameters = _json(base["model_parameters"])
    reference = model_parameters.get("models", {}).get("wtg_sim_physical")
    if not isinstance(reference, dict) or reference.get("device_kind") != "wtg":
        raise ValueError("missing authoritative physical wind turbine model")
    definition = json.loads(json.dumps(reference))
    definition["controller_mode"] = "local"

    _register_devices(db, count, _CHANNELS, _GATEWAY_HOST)
    scenario: dict[str, Any] = {
        "version": "1.0.0",
        "description": f"{count} independent real WTG models, 500 sampled channels each",
        "source": {"kind": "simulation", "interval_seconds": 0.1, "seed": 43},
        "weather": source["weather"],
        "devices": [],
        "gateways": [],
    }
    for index in range(1, count + 1):
        device_id = f"WTG_CAP{index:03d}"
        gateway_id = f"gateway:capacity:{index:03d}"
        port = _GATEWAY_PORT_START + index - 1
        _insert(
            db,
            "task_gateway",
            (
                "id",
                "gateway_id",
                "device_id",
                "listen_host",
                "listen_port",
                "control",
                "enabled",
                "description",
            ),
            (
                gateway_id,
                "gateway-g2",
                device_id,
                _GATEWAY_HOST,
                port,
                json.dumps({"enabled": False, "target": {"kind": "none"}, "mappings": []}),
                1,
                "Independent capacity Gateway G2 Modbus listener",
            ),
        )
        scenario["devices"].append({"device_id": device_id, "model_ref": _MODEL})
        scenario["gateways"].append(
            {
                "gateway_id": gateway_id,
                "device_id": device_id,
                "variable_mapping_policy": "point_name",
            }
        )

    _insert(
        db,
        "task_data_generator",
        ("id", "generator_id", "scenario", "model_parameters", "enabled", "description"),
        (
            f"data-generator:capacity-{count}",
            "data-generator",
            json.dumps(scenario, separators=(",", ":")),
            json.dumps(
                {"models": {_MODEL: definition}, "point_models": _point_models()},
                separators=(",", ":"),
            ),
            1,
            f"E2E {count} WTG ×500×10Hz",
        ),
    )
    # 容量场只有 G1 读出口。原模板的控制对象指向另一个仿真场景。
    if (
        db.execute(
            "UPDATE task_gateway SET control=? WHERE gateway_id='gateway-g1' "
            "AND id='gateway:gw-g1-wtg'",
            (json.dumps({"enabled": False, "target": {"kind": "none"}, "mappings": []}),),
        ).rowcount
        != 1
    ):
        raise ValueError("missing capacity readback gateway")
    # Only the capacity source is used for the DCEMS power readback. Do not
    # substitute a value in DCEMS or fake physical feedback.
    mapping = _row(
        db, "SELECT * FROM task_delivery WHERE id='gateway_meter_sim-wtg_sim_physical-acq'"
    )
    targets = json.loads(str(mapping["target_mappings"]))
    if not isinstance(targets, list):
        raise ValueError("G1 mapping must contain a JSON list")
    # 原始功率和 EMS 功率共用一个物理源，各自保留原有单位换算。
    if len(targets) != 2 or {item["variable_id"] for item in targets} != {
        "sim_active_power__wtg_sim",
        "emsPowAct",
    }:
        raise ValueError("unexpected capacity power targets")
    for target in targets:
        if (target["source_device_id"], target["source_point_id"]) != (
            "WTG_SIM01",
            "sim_active_power__wtg_sim",
        ):
            raise ValueError("unexpected capacity power source")
        target["source_device_id"] = "WTG_CAP001"
        target["source_point_id"] = "cap_sensor_001"
    from tests.support.simulation_tasks import publish_simulation

    publish_simulation(db, interval=100, only_model=_MODEL)
    db.execute("UPDATE task_delivery SET enabled=0,retired=1 WHERE id=?", (mapping["id"],))
    route = dict(mapping)
    route.update(
        id="gateway_meter_capacity",
        collector_task_id=f"simulation:{_MODEL}",
        target_mappings=json.dumps(targets, separators=(",", ":")),
    )
    _insert(db, "task_delivery", tuple(route), tuple(route.values()))
    db.execute(
        "UPDATE serv_data_generator SET "
        "output_max_inflight=64, max_points_per_batch=1000 "
        "WHERE id='data-generator'"
    )
    db.execute("UPDATE serv_gateway SET max_active_rpcs=256 WHERE id='gateway-g2'")


def _register_devices(db: sqlite3.Connection, count: int, width: int, host: str) -> None:
    """共用实际点表、设备地址与批量读取配置，保持每台一个独立端口。"""
    _insert(
        db,
        "pt_set",
        ("id", "name", "description"),
        (_POINT_SET, _POINT_SET, f"Independent {width}-channel capacity turbine"),
    )
    _insert(
        db,
        "pt_table",
        ("name", "protocol", "description"),
        (_TABLE, "modbus", f"E2E isolated {width}-channel WTG"),
    )
    for index in range(1, width + 1):
        name = f"cap_sensor_{index:03d}"
        _insert(
            db,
            "pt_business_point",
            ("name", "dtype", "unit", "description"),
            (name, "float32", "watt", "Independent telemetry channel"),
        )
        _insert(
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
                _POINT_SET,
                "modbus",
                "float32",
                name,
                "watt",
                1.0,
                0.0,
                "WTG Modbus measurement",
            ),
        )
        _insert(
            db,
            "pt_point_ext_modbus",
            ("point_name", "point_set_id", "register_type", "address", "count", "slave_id"),
            (name, _POINT_SET, "holding", 20000 + 2 * (index - 1), 2, 1),
        )
        _insert(
            db,
            "pt_point_group",
            ("point_name", "point_set_id", "group"),
            (name, _POINT_SET, "all"),
        )
        _insert(
            db,
            "pt_point_group",
            ("point_name", "point_set_id", "group"),
            (name, _POINT_SET, "acquisition"),
        )
        _insert(
            db,
            "pt_member",
            ("table_name", "point_name", "point_set_id"),
            (_TABLE, name, _POINT_SET),
        )

    _insert(
        db,
        "dev_model",
        ("id", "name", "device_type", "point_table_name", "description"),
        (_MODEL, _MODEL, "turbine", _TABLE, "E2E independent wind turbine"),
    )
    for index in range(1, count + 1):
        device_id = f"WTG_CAP{index:03d}"
        port = _GATEWAY_PORT_START + index - 1
        _insert(
            db,
            "inst_device",
            (
                "id",
                "name",
                "model_id",
                "farm_id",
                "protocol",
                "ip",
                "port",
                "enabled",
                "description",
            ),
            (
                device_id,
                f"Capacity WTG {index:03d}",
                _MODEL,
                _FARM,
                "modbus",
                host,
                port,
                1,
                "Isolated test supply",
            ),
        )
        db.execute("INSERT INTO dev_group_member VALUES (?,?,?)", (_FARM, _GROUP, device_id))
        _insert(
            db,
            "inst_dev_ext_modbus",
            ("device_id", "slave_id", "word_order", "read_merge_max_gap", "read_plan_cache_size"),
            (device_id, 1, "big_endian", 8, 128),
        )
    db.execute(
        "UPDATE serv_collector SET max_samples_per_batch=1000, "
        "max_batch_bytes=MAX(max_batch_bytes, 1048576), max_workers=64, "
        "redis_inflight_requests=MAX(redis_inflight_requests, "
        "(SELECT count(*) FROM inst_device WHERE enabled AND farm_id='simulation')) "
        "WHERE id='collector'"
    )
    if (
        db.execute(
            "SELECT COUNT(*) FROM inst_device WHERE model_id=? AND enabled=1", (_MODEL,)
        ).fetchone()[0]
        != count
    ):
        raise ValueError("capacity WTG instance count mismatch")
    if (
        db.execute("SELECT COUNT(*) FROM pt_member WHERE table_name=?", (_TABLE,)).fetchone()[0]
        != width
    ):
        raise ValueError("capacity WTG point-count mismatch")


def _isolate_random_tasks(db: sqlite3.Connection) -> None:
    """仅在独立场次副本内退役其他采集任务，移除它们对应的写授权。"""
    from contracts.configuration_pb2 import DomainPolicy

    for task, model in db.execute(
        "SELECT id,model_id FROM task_collector WHERE collector_id='collector' "
        "AND model_id<>? AND enabled AND NOT retired",
        (_MODEL,),
    ).fetchall():
        db.execute(
            "UPDATE task_delivery SET enabled=0,retired=1 "
            "WHERE collector_task_id=? AND NOT retired",
            (task,),
        )
        db.execute("UPDATE task_collector SET enabled=0,retired=1 WHERE id=?", (task,))
        for key, raw in db.execute(
            "SELECT id,payload FROM serv_domain_policy WHERE farm_id=? AND kind='binding'",
            (_FARM,),
        ).fetchall():
            binding = DomainPolicy.FromString(raw).binding_spec
            if (binding.consumer, binding.access, binding.resource_id) == (
                "collector",
                "write",
                f"rt-{model}",
            ):
                db.execute("DELETE FROM serv_domain_policy WHERE id=?", (key,))


def create(
    source: Path,
    output: Path,
    count: int,
    *,
    random_host: str | None = None,
    fields: int = _CHANNELS,
) -> None:
    """先复制到独立临时库，事务验证通过后才发布测试数据库。"""
    if random_host is not None:
        from tests.support.fast_random_plc import validate

        validate(count, fields, random_host)
    elif fields != _CHANNELS or count not in _COUNTS:
        raise ValueError(f"approved device counts: {_COUNTS}")
    source = source.resolve(strict=True)
    output = output.absolute()
    if output.is_symlink() or output.parent.is_symlink():
        raise ValueError("isolated test output and parent must not be symlinks")
    if output == source or output.exists():
        raise ValueError("never overwrite the standard seed or an existing run database")
    if not output.parent.is_dir():
        raise ValueError("isolated test output directory is missing")
    validate_standard_seed(source)
    with tempfile.TemporaryDirectory(prefix=".e2e-supply-", dir=output.parent) as temp:
        staging = Path(temp) / "configuration.sqlite3"
        with (
            sqlite3.connect(f"file:{source}?mode=ro", uri=True) as baseline,
            sqlite3.connect(staging) as target,
        ):
            baseline.backup(target)
        with sqlite3.connect(staging) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:
                if random_host is not None:
                    from tests.support.simulation_tasks import publish_simulation

                    _register_devices(db, count, fields, random_host)
                    publish_simulation(db, interval=100, only_model=_MODEL)
                    _isolate_random_tasks(db)
                elif count == 0:
                    _levels(db)
                else:
                    _fleet(db, count)
                from configuration_service.offline import delivery_catalog

                delivery_catalog(db, register=True)
                if db.execute("PRAGMA foreign_key_check").fetchall():
                    raise ValueError("E2E supply has foreign-key violations")
                db.commit()
            except BaseException:
                db.rollback()
                raise
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("E2E supply is not structurally valid")
        validate_standard_seed(staging)
        os.chmod(staging, stat.S_IMODE(source.stat().st_mode))
        os.replace(staging, output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, default=_ROOT / "deploy/windhub_configuration.sqlite3"
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--devices", type=int, required=True)
    parser.add_argument("--random-host", help="独立随机源所在隔离网络的 IPv4 地址")
    parser.add_argument("--fields", type=int, choices=(30, 500), default=_CHANNELS)
    options = parser.parse_args()
    create(
        options.source,
        options.output,
        options.devices,
        random_host=options.random_host,
        fields=options.fields,
    )
    print(
        f"E2E supply ready: {options.output} ({options.devices} turbines, "
        f"{options.fields if options.devices else 0} points/device, "
        f"{'3' if options.devices == 0 else '1'} storage levels)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
