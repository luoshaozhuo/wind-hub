"""离线迁移旧控制任务。原库只读，目标文件必须不存在。"""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from rehearse_configuration_schema import rehearse


def migrate(source: Path, output: Path) -> None:
    """只沿用同场、同设备的有效映射。迁移后需重新确认控制权。"""
    ddl = Path(__file__).resolve().parents[1] / "src/web_admin/src/native-config/configuration.sql"
    with (
        closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as old,
        closing(sqlite3.connect(":memory:")) as db,
        closing(sqlite3.connect(":memory:")) as ref,
    ):
        old.backup(db)
        ref.executescript(ddl.read_text())
        db.row_factory = sqlite3.Row
        rows = db.execute("""SELECT t.*,g.control,g.enabled AS active,s.enabled AS online,
            m.point_table_name
            FROM task_commander t JOIN inst_device d ON t.device_id=d.id
            JOIN serv_commander c ON c.id=t.commander_id AND c.farm_id=d.farm_id
            JOIN dev_model m ON m.id=d.model_id
            LEFT JOIN task_gateway g ON g.id=t.gateway_task_id AND g.device_id=d.id
            LEFT JOIN serv_gateway s ON s.id=g.gateway_id AND s.farm_id=d.farm_id""").fetchall()
        if len(rows) != db.execute("SELECT count(*) FROM task_commander").fetchone()[0]:
            raise ValueError("invalid source task")
        db.executescript("DROP VIEW task_commander_view; DROP TABLE task_commander;")
        for (stmt,) in ref.execute(
            "SELECT sql FROM sqlite_schema WHERE name IN ("
            "'task_commander','task_commander_view',"
            "'task_commander_scope_insert','task_commander_scope_update') "
            "ORDER BY type='table' DESC"
        ):
            db.execute(stmt)
        for row in rows:
            policy = json.loads(row["control"] or "{}")
            points = {}
            if row["active"] and row["online"] and policy.get("enabled") is True:
                for mapping in policy["mappings"]:
                    name = mapping["target_point_id"]
                    match = db.execute(
                        "SELECT p.business_point_name FROM pt_member m "
                        "JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id "
                        "WHERE m.table_name=? AND p.name=?",
                        (row["point_table_name"], name),
                    ).fetchone()
                    if not match or name in points:
                        raise ValueError("unresolved or duplicate point")
                    points[name] = (
                        "continuous"
                        if match[0]
                        in {
                            "active_power_setpoint",
                            "reactive_power_setpoint",
                            "sim_active_power_setpoint",
                            "sim_reactive_power_setpoint",
                            "ads_active_power_setpoint",
                            "ads_reactive_power_setpoint",
                            "i104_active_power_setpoint",
                            "i104_reactive_power_setpoint",
                        }
                        else "discrete"
                    )
            db.execute(
                "INSERT INTO task_commander VALUES(?,?,?,?,?,?)",
                (
                    row["id"],
                    row["commander_id"],
                    row["device_id"],
                    json.dumps(points, sort_keys=True),
                    int(bool(row["enabled"] and points)),
                    row["description"],
                ),
            )
        db.commit()
        if db.execute(
            "SELECT device_id FROM task_commander WHERE enabled "
            "GROUP BY device_id HAVING count(*)>1"
        ).fetchone():
            raise ValueError("multiple active control owners")
        if (
            db.execute("PRAGMA foreign_key_check").fetchone()
            or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
        ):
            raise ValueError("invalid migrated configuration")
        with output.open("xb") as stream:
            stream.write(db.serialize())
    rehearse(output, None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    migrate(args.source, args.output)
