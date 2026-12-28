"""部署域内的持久化、审计与分页。"""

import hashlib
import json
import secrets
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def encode(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value: bytes | bytearray) -> str:
    return hashlib.sha256(value).hexdigest()


def now() -> int:
    return time.time_ns() // 1_000_000


def stamp(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).isoformat()


def database(directory: Path, name: str) -> sqlite3.Connection:
    db = sqlite3.connect(directory / f"{name}.sqlite3", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if not version:
        ddl = Path(__file__).with_name(name + ".sql").read_text(encoding="utf8")
        db.executescript("BEGIN IMMEDIATE;\n" + ddl + "\nCOMMIT;")
    elif version != 1:
        raise RuntimeError("数据库版本不支持")
    if name == "management":
        previous = "0" * 64
        for seq, row in enumerate(db.execute("SELECT * FROM audit ORDER BY seq"), 1):
            expected = digest(
                encode([row["id"], seq, previous, *tuple(row)[4:-1], json.loads(row["detail"])])
            )
            if (
                row["seq"] != seq
                or row["previous_hash"] != previous
                or row["entry_hash"] != expected
            ):
                db.close()
                raise RuntimeError("审计链校验失败")
            previous = expected
    return db


def audit(
    db: sqlite3.Connection,
    result: str,
    *,
    actor: str,
    farm: str | None,
    operation: str | None,
    method: str,
    path: str,
    source: str,
) -> None:
    last = db.execute("SELECT seq,entry_hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
    seq, previous = last or (0, "0" * 64)
    fields = [
        actor,
        "web",
        farm,
        operation,
        now(),
        method + " " + path,
        path,
        result,
    ]
    detail = {"source": source}
    key = secrets.token_hex(16)
    signature = digest(encode([key, seq + 1, previous, *fields, detail]))
    db.execute(
        "INSERT INTO audit VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (key, seq + 1, previous, signature, *fields, encode(detail)),
    )


def initialize(db: sqlite3.Connection, business: sqlite3.Connection) -> None:
    from web_server.infrastructure.persistence.command_state import initialize_checks

    initialize_checks(business)
    with db:
        db.execute("UPDATE operation SET state='unknown' WHERE domain='web' AND state='pending'")
        db.execute("UPDATE publication SET state='unknown' WHERE domain='web' AND state='pending'")
    business.execute(
        "CREATE TABLE IF NOT EXISTS history_export(id TEXT PRIMARY KEY,farm TEXT NOT NULL,"
        "owner TEXT NOT NULL,snapshot TEXT NOT NULL,samples "
        "BLOB,created INTEGER NOT NULL,report BLOB) STRICT"
    )
    business.execute(
        "CREATE TABLE IF NOT EXISTS monitor_sample(farm TEXT,device "
        "TEXT,at INTEGER,version TEXT,"
        "signals BLOB NOT NULL,roles BLOB NOT NULL,PRIMARY KEY(farm,device,at)) STRICT"
    )
    business.execute(
        "CREATE TABLE IF NOT EXISTS dataset(version TEXT,owner TEXT,farm TEXT,selection BLOB,"
        "data BLOB,expires INTEGER,PRIMARY KEY(version,owner)) STRICT"
    )
    with business:
        business.execute(
            "UPDATE analysis_job SET state='failed',ended_ms=? "
            "WHERE state IN ('pending','running')",
            (now(),),
        )
    db.execute(
        "CREATE TABLE IF NOT EXISTS diagnostic(id TEXT PRIMARY KEY,farm TEXT,owner TEXT,"
        "expires INTEGER,data BLOB NOT NULL) STRICT"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS control_draft(farm TEXT,base "
        "TEXT,revision INTEGER,groups_json BLOB,"
        "actor TEXT,op TEXT,PRIMARY KEY(farm,base)) STRICT"
    )
