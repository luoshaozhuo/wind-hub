"""Disposable IEC104 dual-path supply must preserve realtime and route real history."""

from __future__ import annotations

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from tests.cross_module import prepare_iec104_history_supply as supply
from tests.cross_module.prepare_iec104_history_supply import (
    augment_history_supply,
    rewrite_draft,
)

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.mock_service]


def _database() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.executescript(
        """
        CREATE TABLE inst_device (
            id TEXT PRIMARY KEY, farm_id TEXT, "group" TEXT, protocol TEXT,
            enabled INTEGER
        );
        CREATE TABLE task_collector (
            id TEXT PRIMARY KEY, collector_id TEXT, device_group TEXT,
            point_group TEXT, interval_ms INTEGER, enabled INTEGER, description TEXT
        );
        CREATE TABLE task_delivery (
            id TEXT PRIMARY KEY, sink_service_id TEXT, collector_id TEXT,
            device_group TEXT, point_group TEXT, sink_id TEXT, data_level TEXT,
            delivery_mode TEXT, policy TEXT, period_ms INTEGER,
            absolute_threshold REAL, relative_threshold REAL, max_age_ms INTEGER,
            retry_base_ms INTEGER, retry_max_ms INTEGER, dead_letter_subject TEXT,
            target_mappings TEXT, enabled INTEGER, description TEXT
        );
        INSERT INTO inst_device VALUES
            ('WTG_I104_SIM', 'simulation', 'simulation-listen', 'iec104', 1);
        INSERT INTO task_collector VALUES
            ('base-hist', 'collector-reliable', 'simulation', 'all', 1000, 1, 'base'),
            ('existing-realtime', 'collector-realtime', 'simulation-listen',
             'all', 1000, 1, 'realtime');
        INSERT INTO task_delivery
            (id, sink_service_id, collector_id, device_group, point_group,
             sink_id, data_level, delivery_mode, policy, period_ms,
             enabled, description)
            VALUES
            ('base-hist', 'sink-main', 'collector-reliable', 'simulation',
             'all', 'storage', 'protocol', 'reliable', 'all', 1000, 1, 'base'),
            ('existing-realtime', 'sink-main', 'collector-realtime',
             'simulation-listen', 'all', 'ems_redis', 'protocol', 'realtime',
             'all', 100, 1, 'realtime');
        """
    )
    return db


def _draft() -> dict[str, Any]:
    variant = {
        "protocol": "iec104",
        "source_device_id": "WTG_I104_SIM",
        "nats": {
            "stream": "WH_HISTORY",
            "subject": "wh.hist.batch.simulation-listen.collector-realtime.WTG_I104_SIM",
        },
    }
    return {
        "isolated": True,
        "segments": {
            "XMOD-TC-001-01": {"protocols": {"iec104": variant}},
            "XMOD-TC-003-01": {"protocols": {"iec104": variant}},
        },
    }


def test_history_supply_adds_reliable_path_without_disabling_realtime() -> None:
    with _database() as db:
        farm, collector = augment_history_supply(db)
        assert (farm, collector) == ("simulation", "collector-reliable")
        assert db.execute(
            "SELECT collector_id, device_group, point_group FROM task_collector "
            "WHERE id='int_i104_reliable'"
        ).fetchone() == ("collector-reliable", "simulation-listen", "all")
        assert db.execute(
            "SELECT collector_id, device_group, delivery_mode FROM task_delivery "
            "WHERE id='int_i104_history'"
        ).fetchone() == ("collector-reliable", "simulation-listen", "reliable")
        assert db.execute(
            "SELECT collector_id, delivery_mode FROM task_delivery " "WHERE id='existing-realtime'"
        ).fetchone() == ("collector-realtime", "realtime")
    draft = _draft()
    updated = rewrite_draft(draft, farm, collector)
    for tc in ("XMOD-TC-001-01", "XMOD-TC-003-01"):
        assert updated["segments"][tc]["protocols"]["iec104"]["nats"]["subject"] == (
            "wh.hist.batch.simulation.collector-reliable.WTG_I104_SIM"
        )
    assert (
        draft["segments"]["XMOD-TC-001-01"]["protocols"]["iec104"]["nats"]["subject"]
        != updated["segments"]["XMOD-TC-001-01"]["protocols"]["iec104"]["nats"]["subject"]
    )


def test_history_supply_rejects_reuse_and_missing_historical_route() -> None:
    with _database() as db:
        augment_history_supply(db)
        with pytest.raises(ValueError, match="already provisioned"):
            augment_history_supply(db)
        db.execute("DELETE FROM task_delivery WHERE delivery_mode='reliable'")
        with pytest.raises(ValueError, match="no enabled reliable Sink"):
            augment_history_supply(db)


def test_history_draft_rejects_unisolated_or_wrong_device() -> None:
    draft = _draft()
    draft["isolated"] = False
    with pytest.raises(ValueError, match="isolated"):
        rewrite_draft(draft, "simulation", "collector-reliable")
    draft["isolated"] = True
    draft["segments"]["XMOD-TC-003-01"]["protocols"]["iec104"]["source_device_id"] = "OTHER"
    with pytest.raises(ValueError, match="identity mismatch"):
        rewrite_draft(draft, "simulation", "collector-reliable")


def test_history_supply_main_writes_valid_roundtrip_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "source.sqlite3"
    output_db = tmp_path / "history.sqlite3"
    draft_path = tmp_path / "draft.json"
    output_draft = tmp_path / "history.json"
    with closing(_database()) as original, closing(sqlite3.connect(source)) as disk:
        original.backup(disk)
        disk.commit()
    draft_path.write_text(json.dumps(_draft()), encoding="utf-8")
    source_before = source.read_bytes()
    monkeypatch.setattr(supply, "_disposable_output", lambda _path: None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "prepare_iec104_history_supply",
            "--source-db",
            str(source),
            "--output-db",
            str(output_db),
            "--draft",
            str(draft_path),
            "--output-draft",
            str(output_draft),
        ],
    )
    assert supply.main() == 0
    assert output_draft.read_bytes().endswith(b"\\n")
    updated = json.loads(output_draft.read_text(encoding="utf-8"))
    assert (
        updated["segments"]["XMOD-TC-003-01"]["protocols"]["iec104"]["nats"]["subject"]
        == "wh.hist.batch.simulation.collector-reliable.WTG_I104_SIM"
    )
    with sqlite3.connect(output_db) as db:
        assert db.execute("SELECT COUNT(*) FROM task_collector").fetchone()[0] == 3
    assert source.read_bytes() == source_before
    assert json.loads(draft_path.read_text(encoding="utf-8")) == _draft()
    with pytest.raises(FileExistsError):
        supply.main()
