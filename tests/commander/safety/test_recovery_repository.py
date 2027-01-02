"""验证未决记录保留、收敛事务原子性和重启保护。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from commander.domain.command import CommandSpec, CommandState
from commander.infrastructure.persistence.safety_store import RepositoryError, SafetyStore

from ..seed_safety import seed_accept, seed_transition

pytestmark = pytest.mark.module


def test_upgrade_rebuilds_blocks_from_unknown_before_history_cleanup(tmp_path: Path) -> None:
    path = tmp_path / "upgrade.db"
    repository = SafetyStore(path)
    command = seed_accept(
        repository,
        [CommandSpec("WT01", "setpoint", 1.0, "revision-1")],
        caller_id="ops",
    )[0]
    repository.recover()
    repository.close()
    upgraded = SafetyStore(path)
    try:
        assert upgraded.recovery_blocked_devices() == frozenset({"WT01"})
        assert upgraded.unknown_commands_for_device("WT01") == (command.command_id,)
    finally:
        upgraded.close()


def test_unknown_retained_until_settlement_and_reopen(tmp_path: Path) -> None:
    path = tmp_path / "journal.db"
    repo = SafetyStore(path)
    commands = seed_accept(
        repo, [CommandSpec("WT01", p, 1.0, "rev") for p in ("p", "q")], caller_id="ops"
    )
    ids = tuple(c.command_id for c in commands)
    seed_transition(repo, ids[0], CommandState.EXECUTING)
    repo.close()
    repo = SafetyStore(path)
    try:
        assert set(repo.recover()) == set(ids)
        for invalid in ((), ids[:1], (ids[0], ids[0]), ("foreign",)):
            with pytest.raises(RepositoryError):
                repo.commit_settlement("WT01", invalid)
        with sqlite3.connect(path) as db:
            db.execute(
                "CREATE TRIGGER abort_second BEFORE DELETE ON pending_io "
                "WHEN (SELECT count(*) FROM "
                "pending_io)=1 "
                "BEGIN SELECT RAISE(ABORT,'test'); END"
            )
        with pytest.raises(RepositoryError):
            repo.commit_settlement("WT01", ids)
        assert repo.recovery_blocked_devices() == {"WT01"}
        assert set(repo.unknown_commands_for_device("WT01")) == set(ids)
        with sqlite3.connect(path) as db:
            db.execute("DROP TRIGGER abort_second")
        repo.commit_settlement("WT01", ids)
        assert not repo.unknown_commands_for_device("WT01")
    finally:
        repo.close()
    repo = SafetyStore(path)
    try:
        assert not repo.recover() and not repo.recovery_blocked_devices()
        assert repo.reserved(commands[0].request_id, "ops")
        assert not repo.unknown_commands_for_device("WT01")
    finally:
        repo.close()


@pytest.mark.parametrize("broken", [False, True])
def test_reject_unknown_journal_without_rewriting_events(tmp_path: Path, broken: bool) -> None:
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as db:
        db.executescript("""
        CREATE TABLE repository_meta(key TEXT PRIMARY KEY,value TEXT);
        INSERT INTO repository_meta VALUES('schema_version','1'),('receive_seq','32');
        CREATE TABLE command_events(event_seq INTEGER PRIMARY KEY,event_id TEXT,
          command_id TEXT,event_type TEXT,occurred_at TEXT,state TEXT,caller_id TEXT,
          request_id TEXT,device_id TEXT,point_id TEXT,config_reference TEXT,
          requested_value BLOB,receive_seq INTEGER,attempts INTEGER,publish_state TEXT,
          published_at TEXT);
        INSERT INTO command_events VALUES(1,'event','cmd','ACCEPTED',
          '2026-01-01T00:00:00+00:00','ACCEPTED','ops','req','wt','point','rev',
          '42',32,2,'PENDING',NULL);
        CREATE TABLE command_task_request(service TEXT,task TEXT,device TEXT,gateway TEXT,
          running INTEGER,caller TEXT,request_id TEXT,revision TEXT);
        INSERT INTO command_task_request VALUES('svc','task','wt','gw',1,'ops','run','rev');
        """)
        if broken:
            db.execute("UPDATE command_events SET event_type='INVALID'")
    with pytest.raises(RuntimeError, match="offline review"):
        SafetyStore(path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT event_id,event_type FROM command_events").fetchall() == [
            ("event", "INVALID" if broken else "ACCEPTED")
        ]
        assert db.execute(
            "SELECT value FROM repository_meta WHERE key='receive_seq'"
        ).fetchone() == ("32",)
