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
CREATE TABLE safety(
 id TEXT PRIMARY KEY,caller TEXT NOT NULL,request TEXT NOT NULL,device TEXT NOT NULL,
 seq INTEGER NOT NULL UNIQUE,spec TEXT NOT NULL,received TEXT NOT NULL,state TEXT NOT NULL,
 outcome TEXT,code TEXT,message TEXT,updated TEXT NOT NULL,dispatched TEXT,
 settled INTEGER NOT NULL CHECK(settled IN (0,1)),until_ms INTEGER NOT NULL
) STRICT;
CREATE INDEX safety_request ON safety(caller,request,seq);
CREATE INDEX safety_unsettled ON safety(device,state) WHERE settled=0;
CREATE INDEX safety_expiry ON safety(until_ms) WHERE settled=1;
"""


def initialize(db: sqlite3.Connection) -> None:
    """仅初始化空库，旧库须先离线核对，不能自动丢弃设备阻断状态。"""
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not tables:
        db.executescript("BEGIN IMMEDIATE;" + _SCHEMA + "COMMIT;")
    elif tables != {"safety", "repository_meta", "command_task", "task_receipt"}:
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
