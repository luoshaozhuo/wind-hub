"""Commander 短期身份与设备安全状态。"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime

_SCHEMA = """
CREATE TABLE repository_meta(name TEXT PRIMARY KEY,value TEXT NOT NULL) STRICT;
CREATE TABLE command_task(task_id TEXT PRIMARY KEY,desired INTEGER NOT NULL CHECK(desired IN (0,1)),
 changed_ms INTEGER NOT NULL,config_hash TEXT NOT NULL) STRICT;
CREATE TABLE task_receipt(actor TEXT,request_id TEXT,digest TEXT NOT NULL,
 changed_ms INTEGER NOT NULL,
 PRIMARY KEY(actor,request_id)) STRICT;
CREATE TABLE request_guard(
 token BLOB PRIMARY KEY,until_ms INTEGER NOT NULL
) STRICT;
CREATE INDEX guard_expiry ON request_guard(until_ms);
CREATE TABLE pending_io(
 id TEXT PRIMARY KEY,token BLOB NOT NULL REFERENCES request_guard(token),
 device TEXT NOT NULL,uncertain INTEGER NOT NULL CHECK(uncertain IN (0,1))
) STRICT;
CREATE INDEX pending_token ON pending_io(token);
CREATE INDEX pending_device ON pending_io(device,uncertain);
"""


def initialize(db: sqlite3.Connection) -> None:
    """仅初始化空库，旧库须先离线核对，不能自动丢弃设备阻断状态。"""
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not tables:
        db.executescript("BEGIN IMMEDIATE;" + _SCHEMA + "COMMIT;")
    elif tables != {
        "request_guard",
        "pending_io",
        "repository_meta",
        "command_task",
        "task_receipt",
    }:
        raise RuntimeError("unrecognized Commander safety database; offline review required")


def encode(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def millis(iso: str) -> int:
    instant = datetime.fromisoformat(iso)
    if instant.tzinfo is None:
        raise ValueError("missing UTC offset")
    return int(instant.timestamp() * 1000)


def save_intent(
    db: sqlite3.Connection,
    service: str,
    task: str,
    device: str,
    binding: str,
    running: bool,
    caller: str,
    request_id: str,
    revision: str,
    changed_ms: int,
) -> bool:
    actor = encode([service, caller]).decode()
    reply = encode([service, task, device, binding, bool(running), revision])
    digest = hashlib.sha256(reply).hexdigest()
    old = db.execute(
        "SELECT digest FROM task_receipt WHERE actor=? AND request_id=?", (actor, request_id)
    ).fetchone()
    if old:
        if old[0] != digest:
            raise FileExistsError("task request id conflict")
        return False
    db.execute("DELETE FROM task_receipt WHERE changed_ms<=?", (changed_ms - 60_000,))
    if db.execute("SELECT count(*) FROM task_receipt").fetchone()[0] >= 4096:
        raise OverflowError("task receipt capacity exhausted")
    db.execute("INSERT INTO task_receipt VALUES(?,?,?,?)", (actor, request_id, digest, changed_ms))
    db.execute(
        """INSERT INTO command_task VALUES(?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET
      desired=excluded.desired,changed_ms=excluded.changed_ms,config_hash=excluded.config_hash""",
        (task, int(running), changed_ms, revision),
    )
    db.execute(
        "INSERT OR REPLACE INTO repository_meta VALUES(?,?)",
        ("route:" + task, encode([service, device, binding]).decode()),
    )
    return True
