"""Commander v1 strict journal and transactional import of pre-versioned databases."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from typing import Any

_SCHEMA = """
PRAGMA user_version=1;
CREATE TABLE repository_meta(name TEXT PRIMARY KEY,value TEXT NOT NULL) STRICT;
CREATE TABLE command_events(caller_id TEXT, request_id TEXT, item_no INTEGER, seq INTEGER,
command_id TEXT NOT NULL, task_id TEXT NOT NULL, device_id TEXT NOT NULL, point_id TEXT NOT
NULL, fingerprint TEXT NOT NULL, receive_seq INTEGER NOT NULL,
 event_kind TEXT NOT NULL CHECK(event_kind IN ('ACCEPTED', 'CONNECTING', 'EXECUTING',
'COMPLETED', 'SETTLEMENT', 'FEEDBACK')),
 state TEXT NOT NULL CHECK(state IN ('ACCEPTED', 'CONNECTING', 'EXECUTING', 'SUCCEEDED',
'FAILED', 'UNKNOWN', 'INTERRUPTED', 'EXPIRED', 'CANCELLED')),
 at_ms INTEGER NOT NULL, dispatched_ms INTEGER, io_settled INTEGER NOT NULL CHECK(io_settled
IN(0, 1)), payload BLOB NOT NULL, published_ms INTEGER,
 CHECK((seq=0 AND event_kind='ACCEPTED') OR (seq>0 AND event_kind<>'ACCEPTED')),
 CHECK((event_kind IN ('ACCEPTED','CONNECTING','EXECUTING') AND state=event_kind)
    OR (event_kind IN ('COMPLETED', 'SETTLEMENT', 'FEEDBACK') AND state IN ('SUCCEEDED',
'FAILED', 'UNKNOWN', 'INTERRUPTED', 'EXPIRED', 'CANCELLED'))),
 PRIMARY KEY(caller_id,request_id,item_no,seq),UNIQUE(command_id,seq)) STRICT;
CREATE UNIQUE INDEX command_terminal ON command_events(command_id) WHERE event_kind='COMPLETED';
CREATE TRIGGER command_append BEFORE INSERT ON command_events WHEN NEW.seq>0 BEGIN
 SELECT RAISE(ABORT,'invalid predecessor') WHERE NOT EXISTS(
  SELECT 1 FROM command_events p WHERE p.command_id=NEW.command_id AND p.seq=NEW.seq-1
  AND (p.caller_id, p.request_id, p.item_no, p.device_id, p.point_id, p.task_id, p.fingerprint,
p.receive_seq)=
      (NEW.caller_id, NEW.request_id, NEW.item_no, NEW.device_id, NEW.point_id, NEW.task_id,
NEW.fingerprint, NEW.receive_seq)
  AND ((p.event_kind IN ('ACCEPTED', 'CONNECTING', 'EXECUTING') AND NEW.event_kind IN
('CONNECTING', 'EXECUTING', 'COMPLETED'))
    OR (p.event_kind IN ('COMPLETED', 'SETTLEMENT', 'FEEDBACK') AND NEW.event_kind IN
('SETTLEMENT', 'FEEDBACK') AND p.state=NEW.state)));
END;
CREATE INDEX command_outbox ON command_events(receive_seq,seq) WHERE published_ms IS NULL;
CREATE TABLE command_task(task_id TEXT PRIMARY KEY, desired INTEGER NOT NULL CHECK(desired IN(0,
1)), changed_ms INTEGER NOT NULL, config_hash TEXT NOT NULL) STRICT;
CREATE TABLE task_receipt(actor TEXT, request_id TEXT, digest TEXT NOT NULL, reply BLOB NOT
NULL, PRIMARY KEY(actor, request_id)) STRICT;
CREATE UNIQUE INDEX command_event_id ON command_events(json_extract(CAST(payload AS TEXT),
'$.event_id'));
CREATE UNIQUE INDEX command_settlement ON command_events(command_id) WHERE event_kind='SETTLEMENT';
CREATE INDEX command_device ON command_events(device_id, event_kind, state);
CREATE INDEX command_request ON command_events(caller_id, request_id, item_no, seq);
"""

_AUXILIARY = """
CREATE TABLE IF NOT EXISTS recovery_blocks (
    device_id TEXT PRIMARY KEY,
    first_unknown_at TEXT NOT NULL
);
-- Retain pre-upgrade audit deliveries. Never consult these rows for write admission.
CREATE TABLE IF NOT EXISTS recovery_decisions (
    decision_id TEXT PRIMARY KEY,
    caller_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    device_id TEXT NOT NULL,
    revision TEXT NOT NULL,
    evidence_digest TEXT NOT NULL,
    token_id TEXT NOT NULL UNIQUE,
    fencing_epoch INTEGER NOT NULL CHECK (fencing_epoch > 0),
    old_instance TEXT NOT NULL,
    new_instance TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    publish_state TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (publish_state IN ('PENDING','PUBLISHED')),
    published_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    UNIQUE(caller_id, request_id)
);
CREATE INDEX IF NOT EXISTS recovery_pending_publish
    ON recovery_decisions(occurred_at) WHERE publish_state='PENDING';
"""


def encode(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def millis(iso: str) -> int:
    instant = datetime.fromisoformat(iso)
    if instant.tzinfo is None:
        raise ValueError("missing UTC offset")
    return int(instant.timestamp() * 1000)


def insert_event(
    db: sqlite3.Connection, event: dict[str, Any], published: int | None = None
) -> None:
    """T1 owns the routing identity. All later events inherit it inside the transaction."""
    key = event["command_id"]
    payload = encode(event)
    old = db.execute(
        "SELECT payload FROM command_events WHERE json_extract(CAST(payload AS "
        "TEXT),'$.event_id')=?",
        (event["event_id"],),
    ).fetchone()
    if old:
        if old[0] != payload:
            raise sqlite3.IntegrityError("event identity reused")
        return
    kind = event["event_type"]
    detail = json.loads(event.get("detail_json") or "{}")
    when = millis(event["occurred_at"])
    if kind == "ACCEPTED":
        identity = (
            event["caller_id"],
            event["request_id"],
            detail.get("request_index", 0),
            0,
            key,
            event.get("task_id", ""),
            event["device_id"],
            event["point_id"],
            detail.get("request_fingerprint", ""),
            event["receive_seq"],
        )
        sent = None
        settled = False
    else:
        previous = db.execute(
            """SELECT caller_id,request_id,item_no,seq+1,command_id,task_id,
          device_id,point_id,fingerprint,receive_seq,dispatched_ms,io_settled
          FROM command_events WHERE command_id=? ORDER BY seq DESC LIMIT 1""",
            (key,),
        ).fetchone()
        if previous is None:
            raise sqlite3.IntegrityError("missing command")
        identity = tuple(previous[:10])
        sent = previous[10]
        if sent is None and detail.get("dispatched_at"):
            sent = millis(detail["dispatched_at"])
        settled = bool(
            previous[11]
            or kind == "SETTLEMENT"
            or (kind == "COMPLETED" and event["state"] != "UNKNOWN")
        )
    db.execute(
        "INSERT INTO command_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (*identity, kind, event["state"], when, sent, int(settled), payload, published),
    )

    if kind == "COMPLETED" and sent is not None:
        db.execute(
            """INSERT INTO repository_meta(name,value)
            SELECT 'feedback:'||command_id,command_id FROM command_events
            WHERE command_id=? AND seq=0 AND (caller_id IN ('energy_manager','gateway')
            OR json_extract(
            json_extract(CAST(payload AS TEXT),'$.detail_json'),'$.operation_id') IS NOT NULL)""",
            (key,),
        )


def save_intent(
    db: sqlite3.Connection,
    service: str,
    task: str,
    device: str,
    gateway: str,
    running: bool,
    caller: str,
    request_id: str,
    revision: str,
    changed_ms: int,
) -> bool:
    actor = encode([service, caller]).decode()
    reply = encode([service, task, device, gateway, bool(running), revision])
    digest = hashlib.sha256(reply).hexdigest()
    old = db.execute(
        "SELECT digest FROM task_receipt WHERE actor=? AND request_id=?", (actor, request_id)
    ).fetchone()
    if old:
        if old[0] != digest:
            raise FileExistsError("task request id conflict")
        return False
    db.execute("INSERT INTO task_receipt VALUES(?,?,?,?)", (actor, request_id, digest, reply))
    db.execute(
        """INSERT INTO command_task VALUES(?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET
      desired=excluded.desired,changed_ms=excluded.changed_ms,config_hash=excluded.config_hash""",
        (task, int(running), changed_ms, revision),
    )
    db.execute(
        "INSERT OR REPLACE INTO repository_meta VALUES(?,?)",
        ("route:" + task, encode([service, device, gateway]).decode()),
    )
    return True


def _import_legacy(db: sqlite3.Connection, tables: set[str]) -> None:
    db.execute("INSERT INTO repository_meta SELECT key,value FROM prior_meta")
    db.row_factory = sqlite3.Row
    try:
        for row in db.execute("SELECT * FROM prior_events ORDER BY event_seq"):
            event = dict(row)
            published = event.pop("published_at")
            state = event.pop("publish_state")
            if (state == "PUBLISHED") != bool(published):
                raise ValueError("inconsistent legacy publication")
            attempts = event.pop("attempts")
            if isinstance(event["requested_value"], bytes):
                event["requested_value"] = event["requested_value"].decode()
            insert_event(db, event, millis(published) if published else None)
            if attempts:
                db.execute(
                    "INSERT INTO repository_meta VALUES(?,?)",
                    ("retry:" + event["event_id"], str(attempts)),
                )
        if "io_settlements" in tables:
            for row in db.execute("SELECT * FROM io_settlements"):
                event = {k: row[k] for k in ("event_id", "command_id", "device_id", "occurred_at")}
                event.update(event_type="SETTLEMENT", state="UNKNOWN")
                insert_event(
                    db, event, millis(row["published_at"]) if row["published_at"] else None
                )
                if row["attempts"]:
                    db.execute(
                        "INSERT INTO repository_meta VALUES(?,?)",
                        ("retry:" + event["event_id"], str(row["attempts"])),
                    )
            db.execute("DROP TABLE io_settlements")
        if "command_task_request" in tables:
            for row in db.execute(
                "SELECT service,task,device,gateway,running,caller,request_id,revision "
                "FROM command_task_request ORDER BY rowid"
            ):
                save_intent(
                    db, row[0], row[1], row[2], row[3], bool(row[4]), row[5], row[6], row[7], 0
                )
            db.execute("DROP TABLE command_task_request")
        db.execute("DROP TABLE prior_events")
        db.execute("DROP TABLE prior_meta")
    finally:
        db.row_factory = None


def initialize(db: sqlite3.Connection) -> None:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if version not in (0, 1):
        raise ValueError("unsupported Commander database version")
    legacy = version == 0 and bool(tables)
    if legacy and (
        not {"repository_meta", "command_events"} <= tables
        or db.execute("SELECT value FROM repository_meta WHERE key='schema_version'").fetchone()
        != ("1",)
    ):
        raise ValueError("unrecognized legacy journal")
    rename = (
        "ALTER TABLE command_events RENAME TO prior_events; ALTER TABLE "
        "repository_meta RENAME TO prior_meta;"
        if legacy
        else ""
    )
    try:
        db.executescript(
            "BEGIN IMMEDIATE;" + rename + (_SCHEMA if version == 0 else "") + _AUXILIARY
        )
        if legacy:
            _import_legacy(db, tables)
        db.execute("INSERT OR IGNORE INTO repository_meta VALUES('schema_version','1')")
        if db.execute(
            "SELECT value FROM repository_meta WHERE name='schema_version'"
        ).fetchone() != ("1",):
            raise ValueError("unsupported journal format")
        db.execute("""INSERT OR IGNORE INTO recovery_blocks(device_id,first_unknown_at)
            SELECT device_id,json_extract(CAST(payload AS TEXT),'$.occurred_at')
            FROM command_events e
            WHERE event_kind='COMPLETED' AND state='UNKNOWN' AND NOT EXISTS
            (SELECT 1 FROM command_events s WHERE s.command_id=e.command_id
            AND s.event_kind='SETTLEMENT')""")
        db.commit()
    except BaseException:
        db.rollback()
        raise
