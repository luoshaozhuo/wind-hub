"""Prepare *new disposable copies* for concurrent IEC104 realtime and history INT.

Run before the isolated Configuration service starts. Never touches the
published release Seed or an already signed manifest. No Vendor changes.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

_DEVICE = "WTG_I104_SIM"
_HISTORY_TASK = "int_i104_reliable"
_HISTORY_ROUTE = "int_i104_history"


def augment_history_supply(database: sqlite3.Connection) -> tuple[str, str]:
    """Add a second, independent Collector owner for the existing IEC104 group."""
    rows = database.execute(
        'SELECT farm_id, "group" FROM inst_device WHERE id=? AND protocol=? AND enabled=1',
        (_DEVICE, "iec104"),
    ).fetchall()
    if len(rows) != 1 or rows[0][1] != "simulation-listen":
        raise ValueError("expected one enabled IEC104 realtime device in simulation-listen")
    farm_id, group = rows[0]
    tasks = database.execute(
        "SELECT collector_id, interval_ms FROM task_collector "
        "WHERE collector_id='collector-reliable' AND point_group='all' AND enabled=1 "
        "ORDER BY id LIMIT 1"
    ).fetchall()
    if not tasks:
        raise ValueError("no enabled complete-point reliable Collector task to clone")
    collector_id, interval_ms = tasks[0]
    routes = database.execute(
        "SELECT id FROM task_delivery WHERE collector_id=? AND delivery_mode='reliable' "
        "AND enabled=1 ORDER BY id LIMIT 1",
        (collector_id,),
    ).fetchall()
    if not routes:
        raise ValueError("no enabled reliable Sink history route to clone")
    if database.execute(
        "SELECT 1 FROM task_collector WHERE id=?", (_HISTORY_TASK,)
    ).fetchone() or database.execute(
        "SELECT 1 FROM task_delivery WHERE id=?", (_HISTORY_ROUTE,)
    ).fetchone():
        raise ValueError("IEC104 history supply already provisioned")
    database.execute(
        "INSERT INTO task_collector "
        "(id, collector_id, device_group, point_group, interval_ms, enabled, description) "
        "VALUES (?, ?, ?, 'all', ?, 1, 'Isolated IEC104 reliable GI history')",
        (_HISTORY_TASK, collector_id, group, interval_ms),
    )
    database.execute(
        "INSERT INTO task_delivery "
        "(id, sink_service_id, collector_id, device_group, point_group, sink_id, "
        "data_level, delivery_mode, policy, period_ms, absolute_threshold, "
        "relative_threshold, max_age_ms, retry_base_ms, retry_max_ms, "
        "dead_letter_subject, target_mappings, enabled, description) "
        "SELECT ?, sink_service_id, ?, ?, 'all', sink_id, data_level, delivery_mode, "
        "policy, period_ms, absolute_threshold, relative_threshold, max_age_ms, "
        "retry_base_ms, retry_max_ms, dead_letter_subject, target_mappings, 1, "
        "'Isolated IEC104 reliable history outlet' "
        "FROM task_delivery WHERE id=?",
        (_HISTORY_ROUTE, collector_id, group, routes[0][0]),
    )
    return str(farm_id), str(collector_id)


def rewrite_draft(draft: dict[str, Any], farm_id: str, collector_id: str) -> dict[str, Any]:
    if draft.get("isolated") is not True:
        raise ValueError("only isolated INT manifests may be prepared")
    result = json.loads(json.dumps(draft))
    for tc in ("XMOD-TC-001-01", "XMOD-TC-003-01"):
        variant = result["segments"][tc]["protocols"]["iec104"]
        if variant["source_device_id"] != _DEVICE or variant["protocol"] != "iec104":
            raise ValueError(f"{tc}: IEC104 source identity mismatch")
        variant["nats"]["subject"] = (
            f"wh.hist.batch.{farm_id}.{collector_id}.{_DEVICE}"
        )
    return result


def _disposable_output(path: Path) -> None:
    if path.exists() or path.is_symlink():
        raise FileExistsError(f"refusing to overwrite isolated supply: {path}")
    parent = path.parent.resolve()
    if not parent.as_posix().startswith("/tmp/windhub-int-"):
        raise ValueError("outputs must be under an isolated /tmp/windhub-int-* directory")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-db", type=Path, required=True)
    parser.add_argument("--output-db", type=Path, required=True)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--output-draft", type=Path, required=True)
    args = parser.parse_args()
    for path in (args.source_db, args.draft):
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"source must be a regular file: {path}")
    for path in (args.output_db, args.output_draft):
        _disposable_output(path)
    if args.output_db == args.output_draft:
        raise ValueError("database and draft outputs must differ")
    draft = json.loads(args.draft.read_text(encoding="utf-8"))
    # The input database is never opened for writing; all changes occur on a
    # new copy. If anything fails, discard the output rather than signing it.
    # O_EXCL guarantees a concurrent invocation cannot overwrite another run.
    fd = os.open(args.output_db, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    created_draft = False
    try:
        with os.fdopen(fd, "wb") as target, args.source_db.open("rb") as source:
            shutil.copyfileobj(source, target)
            target.flush()
            os.fsync(target.fileno())
        with closing(sqlite3.connect(args.output_db)) as database:
            with database:
                farm_id, collector_id = augment_history_supply(database)
                updated = rewrite_draft(draft, farm_id, collector_id)
        with args.output_draft.open("x", encoding="utf-8") as stream:
            created_draft = True
            stream.write(json.dumps(updated, ensure_ascii=False, indent=2) + "\\n")
    except Exception:
        args.output_db.unlink(missing_ok=True)
        if created_draft:
            args.output_draft.unlink(missing_ok=True)
        raise
    print("INT_IEC104_HISTORY_PREPARED=YES")
    print(f"INT_HISTORY_DB={args.output_db}")
    print(f"INT_HISTORY_DRAFT={args.output_draft}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
