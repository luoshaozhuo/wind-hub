"""隔离场景从真实种子构造有序采集和四类控制。"""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from contracts import energy_manager_pb2 as em
from tests.support.functional_agc import target
from tests.support.functional_capture import read_layouts
from tests.support.functional_worlds import prepare

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


@pytest.mark.parametrize("manager", [False, True])
def test_ordered_world(tmp_path: Path, manager: bool) -> None:
    root = tmp_path / "world"
    prepare(root, manager=manager, ordered=True)
    path = root / "configuration.sqlite3"
    layouts = read_layouts(path)
    assert len(layouts) == 7
    with closing(sqlite3.connect(path)) as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute(
            "SELECT DISTINCT collector_id FROM task_collector WHERE enabled"
        ).fetchall() == [("collector-reliable",)]
        if manager:
            assert dict(
                db.execute(
                    "SELECT control_mode,count(*) FROM serv_energy_manager_policy "
                    "GROUP BY control_mode"
                )
            ) == {"AGC": 2, "AVC": 2, "PFR": 2, "INR": 2}
        else:
            assert (root / "data.json").exists()


@pytest.mark.parametrize("kind", ["pfr", "inr"])
def test_frequency_event(kind: str) -> None:
    stamp = datetime.now(UTC)
    first, second = [target(1500, stamp, frequency=kind, event_id="event") for _ in range(2)]
    assert first.request_id != second.request_id
    assert first.action_active and first.event_id == second.event_id == "event"
    assert first.control_mode == (em.CONTROL_MODE_PFR if kind == "pfr" else em.CONTROL_MODE_INR)
    assert getattr(first.target, "p_" + kind + "_kw") == 1500
    with pytest.raises(ValueError):
        target(1500, stamp, frequency=kind)
