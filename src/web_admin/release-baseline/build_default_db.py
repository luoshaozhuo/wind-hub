#!/usr/bin/env python3
"""Generate the optional, deliberately inactive hybrid-farm database from original_db."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FARM = "demo_hybrid"
DESCRIPTION = "发布示例 · 非现场配置；地址、设备与任务均用于离线演示。"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def insert(db: sqlite3.Connection, table: str, **values: object) -> None:
    fields = ", ".join(f'"{key}"' for key in values)
    slots = ", ".join("?" for _ in values)
    db.execute(f'INSERT INTO "{table}" ({fields}) VALUES ({slots})', tuple(values.values()))


# Only standard set/group definitions are carried over. Demo devices, addresses
# and tasks are generated independently, not copied from a user's working file.
POINT_SETS = {
    "ads_4xems": "4XEMS 风机 ADS",
    "bess_sim": "储能仿真",
    "dcems_g1": "DCEMS 网关 Modbus",
    "grid_pv_sim_shared": "电网与光伏共用",
    "grid_sim": "电网仿真",
    "gw2mw": "2MW 风机 ADS",
    "iec104_wtg": "风机 IEC 104",
    "ppc_sim": "电站控制器仿真",
    "pv_sim": "光伏仿真",
    "tz2mw": "2MW 风机 Modbus",
    "wtg_sim": "风机仿真",
}
POINT_GROUPS = {
    "all": "通用测点",
    "control": "控制测点",
    "converter": "变流器",
    "electrical": "电气测点",
    "generator": "发电机",
    "hub": "轮毂",
    "measurement": "测量",
    "meteorology": "气象测点",
    "pitch": "变桨",
    "status": "状态测点",
    "unclassified": "待审核，非业务分类",
    "weather": "天气",
    "yaw": "偏航",
}


def populate(db: sqlite3.Connection) -> dict[str, int]:
    defaults = json.loads((ROOT.parent / "src/native-config/defaults.json").read_text())
    insert(db, "dev_farm", id=FARM, name="海岬风光储示例场", enabled=1, description=DESCRIPTION)
    for key, label in POINT_SETS.items():
        insert(db, "pt_set", id=key, name=label)
    for key, description in POINT_GROUPS.items():
        insert(db, "pt_group", group=key, description=description)
    fleets = [
        (
            "wind",
            "风机",
            "turbine",
            "modbus",
            "WTG",
            12,
            502,
            "float32",
            (
                "active_power",
                "reactive_power",
                "wind_speed",
                "rotor_speed",
                "pitch_angle",
                "grid_voltage",
                "generator_speed",
                "wind_gust_speed",
            ),
        ),
        (
            "solar",
            "光伏",
            "pv",
            "ads",
            "PV",
            4,
            851,
            "REAL",
            (
                "active_power",
                "reactive_power",
                "pv_dc_voltage",
                "pv_dc_current",
                "pv_dc_power",
                "pv_module_temperature",
                "pv_inverter_efficiency",
                "grid_voltage",
            ),
        ),
        (
            "storage",
            "储能",
            "pcs",
            "iec104",
            "BESS",
            2,
            2404,
            "float32",
            (
                "active_power",
                "reactive_power",
                "battery_soc",
                "battery_soh",
                "battery_voltage",
                "battery_current",
                "battery_temperature",
                "battery_power",
            ),
        ),
    ]
    first_devices: dict[str, str] = {}
    ip_index = 20
    for tech, title, category, protocol, prefix, count, port, raw, signals in fleets:
        model, group, table, point_set = (
            f"demo_{tech}_{x}" for x in ("model", "devices", "table", "set")
        )
        metrics, main = f"demo_{tech}_metrics", f"demo_{tech}_power"
        insert(db, "dev_group", group=group, farm_id=FARM, description=f"{title}设备")
        insert(db, "pt_group", group=metrics, description=f"{title}遥测")
        insert(db, "pt_group", group=main, description=f"{title}有功及无功")
        insert(db, "pt_set", id=point_set, name=f"{title}原始测点", description=DESCRIPTION)
        insert(
            db,
            "pt_table",
            name=table,
            protocol=protocol,
            description=f"{title} {protocol.upper()} 点表",
        )
        insert(
            db,
            "dev_model",
            id=model,
            name=f"示例{title} · {protocol.upper()}",
            device_type=category,
            point_table_name=table,
            description=DESCRIPTION,
        )
        insert(
            db,
            "dev_group",
            group=f"机型 · {model}",
            farm_id=FARM,
            description=f"设备型号：示例{title}",
        )
        for index, business in enumerate(signals):
            unit = db.execute(
                "SELECT unit FROM pt_business_point WHERE name=?", (business,)
            ).fetchone()
            if unit is None:
                raise ValueError(f"Missing released business point: {business}")
            point = f"{tech}_{business}"
            insert(
                db,
                "pt_point",
                name=point,
                set_id=point_set,
                protocol=protocol,
                raw_dtype=raw,
                business_point_name=business,
                raw_unit=unit[0],
                scale=1,
                offset=0,
            )
            ref = {"point_name": point, "point_set_id": point_set}
            if protocol == "modbus":
                insert(
                    db,
                    "pt_point_ext_modbus",
                    **ref,
                    register_type="input",
                    address=index * 2,
                    count=2,
                    slave_id=1,
                )
            elif protocol == "ads":
                insert(db, "pt_point_ext_ads", **ref, symbol=f"DEMO.{point}")
            else:
                insert(db, "pt_point_ext_iec104", **ref, ca=1, ioa=100 + index, type="M_ME_NC_1")
            insert(db, "pt_member", **ref, table_name=table)
            for membership in (metrics, "all", "measurement", "acquisition"):
                insert(db, "pt_point_group", **ref, group=membership)
            if index < 2:
                insert(db, "pt_point_group", **ref, group=main)
        for i in range(1, count + 1):
            identifier = f"{prefix}-{i:02}"
            first_devices.setdefault(tech, identifier)
            ip = f"192.0.2.{ip_index}"
            ip_index += 1
            insert(
                db,
                "inst_device",
                id=identifier,
                name=f"{title} {i:02}",
                model_id=model,
                farm_id=FARM,
                protocol=protocol,
                ip=ip,
                port=port,
                enabled=0,
                description=DESCRIPTION,
            )
            insert(db, "dev_group_member", farm_id=FARM, device_id=identifier, device_group=group)
            extensions: dict[str, dict[str, object]] = {
                "modbus": {"slave_id": 1, "word_order": "big_endian"},
                "ads": {"target_net_id": ip + ".1.1", "twincat_version": "3"},
                "iec104": {},
            }
            insert(db, f"inst_dev_ext_{protocol}", device_id=identifier, **extensions[protocol])
    insert(
        db,
        "inst_broker",
        id="demo_nats",
        name="示例 NATS",
        type="nats",
        hostname="nats.example.invalid",
        port=4222,
        enabled=0,
        description=DESCRIPTION,
    )

    def service(table: str, identifier: str, name: str, port: int, **extra: object) -> None:
        fields = defaults[table] | {
            "id": identifier,
            "name": name,
            "configuration_id": "configuration",
            "hostname": f"{identifier.replace('_', '-')}.example.invalid",
            "port": port,
            "bind_host": "127.0.0.1",
            "enabled": 0,
            "description": DESCRIPTION,
        }
        if table != "serv_storage":
            fields["farm_id"] = FARM
        insert(db, table, **(fields | extra))

    service(
        "serv_collector",
        "demo_collector",
        "示例采集",
        50054,
        broker_id="demo_nats",
    )
    service("serv_sink", "demo_sink", "示例分发服务", 50053, broker_id="demo_nats")
    service("serv_gateway", "demo_gateway", "示例网关", 50055)
    service(
        "serv_commander",
        "demo_commander",
        "示例指令服务",
        50052,
        sqlite_path="/tmp/windhub-demo/commander.sqlite3",
    )
    service(
        "serv_data_generator",
        "demo_generator",
        "示例数据发生器",
        50061,
    )
    for index, (category, device) in enumerate(first_devices.items()):
        gateway = f"demo_gateway_{category}"
        insert(
            db,
            "task_gateway",
            id=gateway,
            gateway_id="demo_gateway",
            device_id=device,
            listen_host="127.0.0.1",
            listen_port=15020 + index,
            control='{"enabled":false,"target":{"kind":"none"},"mappings":[]}',
            enabled=0,
            description=DESCRIPTION,
        )
        insert(
            db,
            "task_commander",
            id=f"demo_command_{category}",
            commander_id="demo_commander",
            device_id=device,
            control_points="{}",
            enabled=0,
            description=DESCRIPTION,
        )
    outputs: list[tuple[str, str, int, str, dict[str, object]]] = [
        ("redis", "redis", 6379, "redis", {"db_index": 0, "key_prefix": "windhub_demo:"}),
        (
            "kafka",
            "kafka",
            9092,
            "kafka",
            {
                "bootstrap_servers": '["kafka.example.invalid:9092"]',
                "topic": "windhub-demo-history",
            },
        ),
        ("gateway", "gateway", 15020, "gateway", {"gateway_id": "demo_gateway_wind"}),
        (
            "modbus",
            "modbus_tcp",
            502,
            "modbus",
            {"unit_id": 1, "register_start": 0, "value_encoding": "float32_be"},
        ),
    ]
    for short, kind, port, extension, fields in outputs:
        identifier = f"demo_output_{short}"
        insert(
            db,
            "inst_sink",
            id=identifier,
            target_type=kind,
            hostname=f"{short}.example.invalid",
            port=port,
            enabled=0,
            description=DESCRIPTION,
        )
        insert(db, f"inst_sink_ext_{extension}", sink_id=identifier, **fields)
    for tech, *_ in fleets:
        for mode, collector in (("realtime", "rt"), ("reliable", "hist")):
            group = f"demo_{tech}_devices"
            points = f"demo_{tech}_metrics"
            service_id = "demo_collector"
            model = f"demo_{tech}_model"
            task = f"demo_collect_{tech}-{model}"
            if mode == "realtime":
                from configuration_service.infrastructure.persistence.task_revision import snapshot

                db.row_factory = sqlite3.Row
                try:
                    data = snapshot(db, model)
                finally:
                    db.row_factory = None
                insert(
                    db,
                    "task_collector",
                    id=task,
                    collector_id=service_id,
                    device_group=group,
                    point_group="acquisition",
                    interval_ms=1000,
                    enabled=0,
                    description=DESCRIPTION,
                    model_id=model,
                    point_snapshot=data,
                )
            insert(
                db,
                "task_delivery",
                id=f"demo_delivery_{tech}_{collector}",
                sink_service_id="demo_sink",
                collector_id=service_id,
                device_group=group,
                point_group=points,
                sink_id="demo_output_redis" if collector == "rt" else "demo_output_kafka",
                data_level="business",
                delivery_mode=mode,
                policy="periodic" if collector == "rt" else None,
                collector_task_id=task,
                sampling_multiplier=1 if collector == "rt" else 5,
                enabled=0,
                description=DESCRIPTION,
            )
    insert(
        db,
        "task_data_generator",
        id="demo_generator_template",
        generator_id="demo_generator",
        scenario="{}",
        model_parameters="{}",
        enabled=0,
        description="停用模板；按实际模拟环境配置场景。",
    )
    service(
        "serv_storage",
        "demo_storage",
        "示例历史存储",
        50057,
        kafka_sink_id="demo_output_kafka",
        kafka_group_id="windhub-demo-storage",
        tdengine_hostname="tdengine.example.invalid",
        tdengine_port=6030,
        cache_directory="/tmp/windhub-demo/cache",
        export_root="/tmp/windhub-demo/export",
        backup_root="/tmp/windhub-demo/backup",
    )
    insert(db, "serv_storage_farm", storage_id="demo_storage", farm_id=FARM)
    tables = (
        "dev_farm",
        "dev_model",
        "dev_group",
        "inst_device",
        "pt_set",
        "pt_point",
        "pt_table",
        "pt_group",
        "inst_broker",
        "inst_sink",
        "task_collector",
        "task_delivery",
        "task_gateway",
        "task_commander",
        "task_data_generator",
    )
    return {table: db.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0] for table in tables}


def build(output: Path) -> None:
    baseline = ROOT / "original_db.sqlite3"
    manifest = json.loads((ROOT / "original_db.manifest.json").read_text())
    if digest(baseline) != manifest["original_db_sha256"]:
        raise ValueError("original_db does not match the released checksum")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as directory:
        staged = Path(directory) / "default_db.sqlite3"
        staged.write_bytes(baseline.read_bytes())
        with closing(sqlite3.connect(staged)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            counts = populate(db)
            from configuration_service.offline import delivery_catalog

            db.row_factory = sqlite3.Row
            delivery_catalog(db, register=True)
            db.row_factory = None
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("invalid demonstration database")
            if db.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("invalid demonstration references")
            db.commit()
        meta = {
            "schema_version": manifest["schema_version"],
            "name": "海岬风光储示例场",
            "kind": "offline_demo",
            "farm_id": FARM,
            "size": staged.stat().st_size,
            "sha256": digest(staged),
            "base_sha256": manifest["original_db_sha256"],
            "rows": counts,
        }
        staged.replace(output / staged.name)
        (output / "default_db.manifest.json").write_text(
            json.dumps(meta, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    build(parser.parse_args().output)
