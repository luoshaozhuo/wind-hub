"""验证未决记录保留、收敛事务原子性和审计补投。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from commander.domain.command import CommandOutcome, CommandSpec, CommandState
from commander.infrastructure.persistence.event_repository import EventRepository, RepositoryError

from ..seed_events import seed_accept, seed_transition

pytestmark = pytest.mark.module


def test_upgrade_rebuilds_blocks_from_unknown_before_history_cleanup(tmp_path: Path) -> None:
    path = tmp_path / "upgrade.db"
    repository = EventRepository(path)
    command = seed_accept(
        repository,
        [CommandSpec("WT01", "setpoint", 1.0, "revision-1")],
        caller_id="ops",
    )[0]
    repository.recover()
    repository.close()
    raw = sqlite3.connect(path)
    try:
        raw.execute("DROP TABLE recovery_blocks")
        raw.commit()
    finally:
        raw.close()

    upgraded = EventRepository(path)
    try:
        assert upgraded.recovery_blocked_devices() == frozenset({"WT01"})
        result = upgraded.get(command.command_id)
        assert result is not None and result.state is CommandState.UNKNOWN
        assert result.outcome is CommandOutcome.UNKNOWN
    finally:
        upgraded.close()


def test_unknown_retained_until_settlement_and_audit(tmp_path: Path) -> None:
    path = tmp_path / "journal.db"
    repo = EventRepository(path, retention_seconds=0)
    commands = seed_accept(
        repo, [CommandSpec("WT01", p, 1.0, "rev") for p in ("p", "q")], caller_id="ops"
    )
    ids = tuple(c.command_id for c in commands)
    seed_transition(repo, ids[0], CommandState.EXECUTING)
    repo.close()
    repo = EventRepository(path, retention_seconds=0)
    try:
        assert repo.recover() == ids
        for event in repo.pending_events():
            repo.mark_published(event["event_id"])
        assert repo.cleanup() == 0
        for invalid in ((), ids[:1], (ids[0], ids[0]), ("foreign",)):
            with pytest.raises(RepositoryError):
                repo.commit_settlement("WT01", invalid)
        assert not repo.pending_events()
        with sqlite3.connect(path) as db:
            db.execute(
                "CREATE TRIGGER abort_second BEFORE INSERT ON io_settlements "
                "WHEN (SELECT count(*) FROM io_settlements)>0 "
                "BEGIN SELECT RAISE(ABORT,'test'); END"
            )
        with pytest.raises(RepositoryError):
            repo.commit_settlement("WT01", ids)
        assert repo.recovery_blocked_devices() == {"WT01"}
        assert not repo.pending_events() and not repo.has_settlement(ids[0])
        with sqlite3.connect(path) as db:
            db.execute("DROP TRIGGER abort_second")
        repo.commit_settlement("WT01", ids)
        assert repo.metrics().pending_events == 2
        assert repo.cleanup() == 0
        events = repo.pending_events()
        assert {e["command_id"] for e in events} == set(ids)
        assert all(e["event_type"] == "IO_SETTLED" for e in events)
        repo.record_publish_failure(events[0]["event_id"])
    finally:
        repo.close()
    repo = EventRepository(path, retention_seconds=0)
    try:
        assert not repo.recover() and not repo.recovery_blocked_devices()
        assert repo.pending_events()[0]["attempts"] == 1
        for ident in ids:
            assert repo.has_settlement(ident)
            result = repo.get(ident)
            assert result is not None and result.outcome == CommandOutcome.UNKNOWN
        for event in repo.pending_events():
            repo.mark_published(event["event_id"])
        assert repo.cleanup() == 2
        assert not repo.has_settlement(ids[0])
    finally:
        repo.close()
