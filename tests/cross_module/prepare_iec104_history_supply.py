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

from configuration_service.infrastructure.persistence.task_revision import validate_bindings
from contracts.acquisition_frame import subject

_DEVICE = "WTG_I104_SIM"
_HISTORY_ROUTE = "int_i104_history"


def augment_history_supply(database: sqlite3.Connection) -> tuple[str, str, str]:
    """复用唯一采集任务，只为缺少协议历史分发的独立 IEC104 设备增加出口。"""
    from configuration_service.infrastructure.persistence.delivery_catalog import catalog

    validate_bindings(database)
    catalog(database, register=True)
    rows = database.execute(
        """
        SELECT d.farm_id,c.id,t.id,t.device_group FROM inst_device d
        JOIN dev_group_member g ON d.id=g.device_id AND d.farm_id=g.farm_id
        JOIN serv_collector c ON c.farm_id=d.farm_id
        JOIN task_collector t ON t.model_id=d.model_id AND t.device_group=g.device_group
            AND t.collector_id=c.id
        WHERE d.id=? AND d.protocol='iec104' AND d.enabled AND c.enabled
            AND t.enabled AND NOT t.retired AND t.point_group='acquisition'
        """,
        (_DEVICE,),
    ).fetchall()
    if len(rows) != 1:
        raise ValueError("expected one IEC104 acquisition owner")
    farm, collector, task, group = rows[0]
    routes = database.execute(
        """SELECT * FROM task_delivery WHERE collector_id=?
        AND delivery_mode='reliable' AND data_level='protocol' AND point_group='all'
        AND device_group=? AND enabled AND NOT retired ORDER BY id""",
        (collector, group),
    )
    names = [field[0] for field in routes.description]
    templates = [dict(zip(names, r, strict=True)) for r in routes]
    if not templates:
        raise ValueError("no enabled reliable Sink history route to clone")
    if any(t["collector_task_id"] == task for t in templates):
        raise ValueError("IEC104 history supply already provisioned")
    route = templates[0]
    route.update(id=_HISTORY_ROUTE, collector_task_id=task)
    database.execute(
        f"INSERT INTO task_delivery VALUES ({','.join('?' for _ in route)})", tuple(route.values())
    )
    from configuration_service.infrastructure.persistence.delivery_catalog import catalog

    validate_bindings(database)
    catalog(database, register=True)
    return farm, collector, task


def rewrite_draft(
    draft: dict[str, Any], farm_id: str, collector_id: str, task_id: str
) -> dict[str, Any]:
    if draft.get("isolated") is not True:
        raise ValueError("only isolated INT manifests may be prepared")
    result = json.loads(json.dumps(draft))
    for tc in ("XMOD-TC-001-01", "XMOD-TC-003-01"):
        variant = result["segments"][tc]["protocols"]["iec104"]
        if variant["source_device_id"] != _DEVICE or variant["protocol"] != "iec104":
            raise ValueError(f"{tc}: IEC104 source identity mismatch")
        variant["nats"]["subject"] = subject(farm_id, collector_id, task_id, _DEVICE)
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
        with closing(sqlite3.connect(args.output_db)) as database, database:
            database.execute("PRAGMA foreign_keys=ON")
            farm_id, collector_id, task_id = augment_history_supply(database)
            updated = rewrite_draft(draft, farm_id, collector_id, task_id)
        with args.output_draft.open("x", encoding="utf-8") as stream:
            created_draft = True
            stream.write(json.dumps(updated, ensure_ascii=False, indent=2) + "\n")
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
