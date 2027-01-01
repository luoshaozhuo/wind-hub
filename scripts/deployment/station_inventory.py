"""从站级标准模板生成锁定的现场预览。仅供核对，禁止直接部署。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from configuration_service.infrastructure.persistence.task_revision import validate_bindings
from configuration_service.offline import check_database
from scripts.deployment.station_bundle import build
from scripts.deployment.station_plan import plan
from scripts.deployment.station_sources import GRID, SOURCES


def preview(
    output: Path, addresses: list[str], station: str, *, upstream: dict[str, str] | None = None
) -> None:
    """风机与并网点使用 Modbus 单元 1。每行对应一个有序机位，不按地址排序。"""
    if not 1 <= len(addresses) <= 254 or not all(type(x) is str for x in [station, *addresses]):
        raise ValueError("invalid inventory")
    slots = dict(enumerate(addresses, 1))
    if upstream is None:
        upstream = {
            "AGC01": "192.168.60.11",
            "AVC01": "192.168.60.12",
            "SUB01": "192.168.60.13",
            "FAST01": "192.168.60.14",
        }
    if set(upstream) != set(SOURCES) or not all(type(v) is str for v in upstream.values()):
        raise ValueError("invalid upstream inventory")
    plan(dict(enumerate([*addresses, station, *upstream.values()], 1)))
    wiring = plan(slots)
    routes = {**upstream, GRID: station, **{f"WTG_SIM{i:02d}": ip for i, ip in slots.items()}}
    output = output.absolute()
    output.mkdir(mode=0o700)
    try:
        with tempfile.TemporaryDirectory(dir=output) as temp:
            scratch = Path(temp) / "source"
            build(scratch, count=len(slots))
            stage = scratch / "candidate"
            for mode in ("em", "dcems"):
                folder = stage / mode
                path = folder / "configuration.sqlite3"
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute("PRAGMA foreign_keys=ON")
                    db.execute("UPDATE task_evaluation SET enabled=0,start_on_boot=0")
                    for table in (
                        "task_data_generator",
                        "serv_data_generator",
                        "task_commander",
                        "serv_commander",
                        "task_gateway",
                        "serv_gateway",
                        "serv_energy_manager",
                    ):
                        db.execute(f"UPDATE {table} SET enabled=0 WHERE enabled")
                    # 禁用整个项目的服务实例。保留模板依赖及历史定义供离线检查。
                    for table in (
                        "serv_collector",
                        "serv_sink",
                        "serv_storage",
                        "serv_energy_evaluator",
                    ):
                        db.execute(f"UPDATE {table} SET enabled=0 WHERE enabled")
                    db.execute("DELETE FROM task_data_generator")
                    db.execute("UPDATE inst_device SET enabled=0 WHERE farm_id!='simulation'")
                    db.execute(
                        "DELETE FROM task_gateway WHERE gateway_id='gateway-g2' "
                        "AND device_id NOT IN (SELECT device_id FROM task_commander)"
                    )
                    db.execute(
                        "UPDATE task_gateway SET control=? WHERE gateway_id='gateway-g2' "
                        "OR json_type(control,'$.simulation') IS NOT NULL",
                        (
                            json.dumps(
                                {"enabled": False, "target": {"kind": "none"}, "mappings": []}
                            ),
                        ),
                    )
                    for device, ip in routes.items():
                        protocol = SOURCES.get(device, "modbus")
                        cursor = db.execute(
                            "UPDATE inst_device SET ip=?,port=?,description=? "
                            "WHERE id=? AND farm_id='simulation' AND protocol=?",
                            (
                                ip,
                                2404 if protocol == "iec104" else 502,
                                "现场标准点表预览，待型号核验",
                                device,
                                protocol,
                            ),
                        )
                        if cursor.rowcount != 1:
                            raise ValueError("missing station device " + device)
                    db.execute(
                        "UPDATE inst_device SET enabled=0 WHERE id IN ('BESS_SIM01','PV_SIM01')"
                    )
                    for model in ("pv_sim_physical", "bess_sim_physical"):
                        task = "station-" + model
                        db.execute(
                            "DELETE FROM serv_domain_policy WHERE farm_id='simulation' "
                            "AND id IN (?,?)",
                            ("writer-" + model, "rt-" + model),
                        )
                        db.execute(
                            "UPDATE task_delivery SET enabled=0 WHERE collector_task_id=?", (task,)
                        )
                        db.execute("UPDATE task_collector SET enabled=0 WHERE id=?", (task,))
                    from scripts.deployment.rebind import rebind

                    rebind(db, "-field")
                    validate_bindings(db)
                    if db.execute("PRAGMA foreign_key_check").fetchone() or db.execute(
                        "PRAGMA integrity_check"
                    ).fetchone() != ("ok",):
                        raise ValueError("invalid station preview")
                check_database(path)
                manifest = folder / "manifest.json"
                info = json.loads(manifest.read_text(encoding="utf-8"))
                info.update(
                    scope="offline_inventory_only",
                    services_enabled=False,
                    station=station,
                    upstream={
                        k: {
                            "ip": v,
                            "protocol": SOURCES[k],
                            "port": 2404 if SOURCES[k] == "iec104" else 502,
                        }
                        for k, v in upstream.items()
                    },
                    routes=wiring["routes"],
                    port=502,
                    unit_id=1,
                )
                info["sha256"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
                manifest.write_text(
                    json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                manifest.chmod(0o600)
            os.rename(stage, output / "preview")
    except BaseException:
        if not any(output.iterdir()):
            output.rmdir()
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--station", required=True, help="标准站级装置地址")
    parser.add_argument("--turbines", nargs="+", required=True, help="按机号排列的风机地址")
    parser.add_argument("--upstream", type=Path, help="装置编号到现场 IP 的 JSON 对象")
    args = parser.parse_args()
    preview(
        args.output,
        args.turbines,
        args.station,
        upstream=json.loads(args.upstream.read_text(encoding="utf-8")) if args.upstream else None,
    )


if __name__ == "__main__":
    main()
