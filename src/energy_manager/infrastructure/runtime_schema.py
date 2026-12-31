"""EnergyManager runtime records, independent of Configuration and EE."""

import sqlite3


def initialize(db: sqlite3.Connection) -> None:
    if db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
        raise ValueError("unsupported EnergyManager runtime database")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
BEGIN IMMEDIATE;
PRAGMA user_version=1;
CREATE TABLE IF NOT EXISTS em_trial(id TEXT PRIMARY KEY, farm_id TEXT NOT NULL, actor TEXT NOT
NULL, request_id TEXT NOT NULL, digest TEXT NOT NULL, plan BLOB NOT NULL, config_hash TEXT NOT
NULL, phase TEXT NOT NULL, start_ms INTEGER NOT NULL, end_ms INTEGER, recovery TEXT NOT NULL,
UNIQUE(actor, request_id)) STRICT;
CREATE TABLE IF NOT EXISTS em_round(trial_id TEXT REFERENCES em_trial, round_no INTEGER
CHECK(round_no>0), case_no INTEGER NOT NULL, repeat_no INTEGER NOT NULL, settings BLOB NOT
NULL, entry BLOB NOT NULL, start_ms INTEGER, end_ms INTEGER, reason TEXT, state TEXT NOT NULL,
status BLOB NOT NULL, PRIMARY KEY(trial_id, round_no)) STRICT;
CREATE TABLE IF NOT EXISTS em_cycle(instance TEXT, cycle_id TEXT, device_id TEXT, trial_id
TEXT, round_no INTEGER, at_ms INTEGER NOT NULL, config_hash TEXT NOT NULL, request_id TEXT,
command_id TEXT, decision TEXT NOT NULL, feedback TEXT, PRIMARY KEY(instance, cycle_id,
device_id), FOREIGN KEY(trial_id, round_no) REFERENCES em_round, CHECK((trial_id IS
NULL)=(round_no IS NULL))) STRICT;
CREATE INDEX IF NOT EXISTS em_cycle_age ON em_cycle(at_ms);
CREATE INDEX IF NOT EXISTS em_cycle_request ON em_cycle(request_id) WHERE request_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS em_history ON em_cycle(trial_id, round_no, at_ms);
CREATE TABLE IF NOT EXISTS em_receipt(actor TEXT, method TEXT, request_id TEXT, digest TEXT
NOT NULL, trial_id TEXT REFERENCES em_trial, reply BLOB NOT NULL, at_ms INTEGER NOT NULL,
PRIMARY KEY(actor, method, request_id)) STRICT;
CREATE TABLE IF NOT EXISTS em_override(device_id TEXT, channel TEXT, request_id TEXT NOT NULL,
actor TEXT NOT NULL, expires_ms INTEGER NOT NULL, state TEXT NOT NULL, target BLOB, PRIMARY
KEY(device_id, channel)) STRICT;
CREATE UNIQUE INDEX IF NOT EXISTS em_override_request ON em_override(request_id);
COMMIT;
""")
