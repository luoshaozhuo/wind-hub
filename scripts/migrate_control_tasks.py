"""在隔离副本上迁移已知控制任务和统一周期配置，验证后排他发布。"""

import argparse
import json
import math
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING

from google.protobuf.message import Message
from google.protobuf.unknown_fields import UnknownFieldSet

from contracts.energy_evaluator_config_pb2 import TaskOptions
from contracts.energy_manager_config_pb2 import (
    EnergyAllocationPolicyOptions,
    EnergyControlModeOptions,
)

if TYPE_CHECKING or __package__:
    from scripts.rehearse_configuration_schema import rehearse
else:
    from rehearse_configuration_schema import rehearse


def _migrate_commander(db: sqlite3.Connection, ref: sqlite3.Connection) -> None:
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


def _check_fields(message: Message, legacy: bool) -> None:
    """仅移除已冻结废弃的字段，拒绝无从解释的扩展或错误线型。"""
    known = {
        "windhub.energy_manager.EnergyControlModeOptions": {(10, 1)},
        "windhub.energy_manager.EnergyAllocationPolicyOptions": {(14, 1), (15, 2)},
        "windhub.energy_evaluator.SignalBinding": {(4, 0)},
    }
    allowed = known.get(message.DESCRIPTOR.full_name, set()) if legacy else set()
    unknown = UnknownFieldSet(message)
    for index in range(len(unknown)):
        entry = unknown[index]
        if (entry.field_number, entry.wire_type) not in allowed:
            raise ValueError("unknown control configuration field")
    for field, value in message.ListFields():
        if field.message_type is not None:
            for item in value if field.is_repeated else (value,):
                _check_fields(item, legacy)


def _options(db: sqlite3.Connection, legacy: bool) -> None:
    for table, kind in (
        ("serv_energy_manager_mode", EnergyControlModeOptions),
        ("serv_energy_manager_policy", EnergyAllocationPolicyOptions),
        ("task_evaluation", TaskOptions),
    ):
        for key, raw in db.execute(f"SELECT rowid, options FROM {table}").fetchall():
            message = kind.FromString(raw)
            _check_fields(message, legacy)
            message.DiscardUnknownFields()
            encoded = message.SerializeToString(deterministic=True)
            if not legacy and encoded != raw:
                raise ValueError("noncanonical configuration")
            if encoded != raw:
                db.execute(f"UPDATE {table} SET options=? WHERE rowid=?", (encoded, key))


def migrate(source: Path, output: Path, *, control_period_s: float | None = None) -> None:
    """原库只读。旧分阶段周期必须显式指定新控制周期，查询周期沿用原值。"""
    if source.is_symlink() or not source.is_file():
        raise ValueError("regular source database required")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    ddl = Path(__file__).resolve().parents[1] / "src/web_admin/src/native-config/configuration.sql"
    with (
        closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as old,
        closing(sqlite3.connect(":memory:")) as db,
        closing(sqlite3.connect(":memory:")) as ref,
    ):
        old.backup(db)
        ref.executescript(ddl.read_text())
        db.row_factory = sqlite3.Row
        if "snapshot_max_bytes" in {r[1] for r in db.execute("PRAGMA table_info(serv_sink)")}:
            db.execute("ALTER TABLE serv_sink DROP COLUMN snapshot_max_bytes")
        columns = {r[1] for r in db.execute("PRAGMA table_info(task_commander)")}
        current = {r[1] for r in ref.execute("PRAGMA table_info(task_commander)")}
        if columns == (current - {"control_points"}) | {"gateway_task_id"}:
            _migrate_commander(db, ref)
        elif columns != current:
            raise ValueError("unsupported Commander schema")
        fields = {r[1] for r in db.execute("PRAGMA table_info(serv_energy_manager)")}
        timers = fields & {
            "control_period_s",
            "query_period_s",
            "t_state_s",
            "t_send_s",
            "t_query_s",
        }
        legacy = timers == {"t_state_s", "t_send_s", "t_query_s"}
        if legacy:
            if (
                control_period_s is None
                or not math.isfinite(control_period_s)
                or control_period_s <= 0
            ):
                raise ValueError("explicit positive --control-period-s required")
            db.executescript("""
                ALTER TABLE serv_energy_manager RENAME COLUMN t_send_s TO control_period_s;
                ALTER TABLE serv_energy_manager RENAME COLUMN t_query_s TO query_period_s;
                ALTER TABLE serv_energy_manager DROP COLUMN t_state_s;
            """)
            db.execute("UPDATE serv_energy_manager SET control_period_s=?", (control_period_s,))
        elif timers != {"control_period_s", "query_period_s"} or control_period_s is not None:
            raise ValueError("unsupported or already migrated control schedule")
        _options(db, legacy)
        db.commit()
        if db.execute(
            "SELECT device_id FROM task_commander WHERE enabled "
            "GROUP BY device_id HAVING count(*)>1"
        ).fetchone():
            raise ValueError("multiple active control owners")
        with tempfile.TemporaryDirectory(dir=output.parent) as folder:
            candidate = Path(folder) / "candidate.sqlite3"
            with candidate.open("xb") as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write(db.serialize())
                stream.flush()
                os.fsync(stream.fileno())
            rehearse(candidate, None)
            os.link(candidate, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--control-period-s", type=float)
    args = parser.parse_args()
    migrate(args.source, args.output, control_period_s=args.control_period_s)
