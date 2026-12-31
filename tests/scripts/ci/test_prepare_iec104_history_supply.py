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
    from tests.cross_module.prepare_control_world import supply_control_world

    db = sqlite3.connect(":memory:")
    seed = Path("deploy/windhub_configuration.sqlite3").resolve()
    with closing(sqlite3.connect(seed.as_uri() + "?mode=ro", uri=True)) as src:
        src.backup(db)
    db.execute("PRAGMA foreign_keys=ON")
    db.row_factory = sqlite3.Row
    with db:
        supply_control_world(db)
        db.execute("""UPDATE task_delivery SET enabled=0,retired=1
          WHERE collector_task_id='simulation:wtg_i104_twin' AND delivery_mode='reliable'""")
    db.row_factory = None
    return db


def _draft() -> dict[str, Any]:
    variant = {
        "protocol": "iec104",
        "source_device_id": "WTG_I104_SIM",
        "nats": {
            "stream": "WH_HISTORY",
            "subject": "wh.hist.batch.simulation.collector.unassigned.WTG_I104_SIM",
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
        farm, collector, task = augment_history_supply(db)
        assert (farm, collector) == ("simulation", "collector")
        assert db.execute(
            "SELECT collector_id, device_group, point_group FROM task_collector "
            "WHERE id='simulation:wtg_i104_twin'"
        ).fetchone() == ("collector", "simulation", "acquisition")
        assert db.execute(
            "SELECT collector_id, device_group, delivery_mode FROM task_delivery "
            "WHERE id='int_i104_history'"
        ).fetchone() == ("collector", "simulation", "reliable")
        assert db.execute(
            "SELECT collector_id, delivery_mode FROM task_delivery "
            "WHERE collector_task_id='simulation:wtg_i104_twin' AND delivery_mode='realtime'"
        ).fetchone() == ("collector", "realtime")
    draft = _draft()
    updated = rewrite_draft(draft, farm, collector, task)
    for tc in ("XMOD-TC-001-01", "XMOD-TC-003-01"):
        assert updated["segments"][tc]["protocols"]["iec104"]["nats"]["subject"] == (
            "wh.hist.batch.simulation.collector.simulation:wtg_i104_twin.WTG_I104_SIM"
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
        db.execute(
            "UPDATE task_delivery SET enabled=0 WHERE delivery_mode='reliable' AND NOT retired"
        )
        with pytest.raises(ValueError, match="no enabled reliable Sink"):
            augment_history_supply(db)


def test_history_draft_rejects_unisolated_or_wrong_device() -> None:
    draft = _draft()
    draft["isolated"] = False
    with pytest.raises(ValueError, match="isolated"):
        rewrite_draft(draft, "simulation", "collector", "task")
    draft["isolated"] = True
    draft["segments"]["XMOD-TC-003-01"]["protocols"]["iec104"]["source_device_id"] = "OTHER"
    with pytest.raises(ValueError, match="identity mismatch"):
        rewrite_draft(draft, "simulation", "collector", "task")


def test_history_supply_main_writes_valid_roundtrip_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "source.sqlite3"
    output_db = tmp_path / "history.sqlite3"
    draft_path = tmp_path / "draft.json"
    output_draft = tmp_path / "history.json"
    with closing(_database()) as original, closing(sqlite3.connect(source)) as disk:
        count = original.execute("SELECT COUNT(*) FROM task_collector").fetchone()[0]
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
    assert output_draft.read_bytes().endswith(b"\n")
    updated = json.loads(output_draft.read_text(encoding="utf-8"))
    assert (
        updated["segments"]["XMOD-TC-003-01"]["protocols"]["iec104"]["nats"]["subject"]
        == "wh.hist.batch.simulation.collector.simulation:wtg_i104_twin.WTG_I104_SIM"
    )
    with sqlite3.connect(output_db) as db:
        assert db.execute("SELECT COUNT(*) FROM task_collector").fetchone()[0] == count
    assert source.read_bytes() == source_before
    assert json.loads(draft_path.read_text(encoding="utf-8")) == _draft()
    with pytest.raises(FileExistsError):
        supply.main()
