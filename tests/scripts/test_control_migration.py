"""旧周期离线迁移、失败不发布以及实际端口展开检查。"""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from scripts.check_local_compose import check
from scripts.migrate_control_tasks import migrate

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_control_timers_are_migrated_only_offline(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.write_bytes(Path("tests/fixtures/worlds/em.sqlite3").read_bytes())
    with closing(sqlite3.connect(old)) as db:
        db.executescript("""
            ALTER TABLE serv_energy_manager RENAME COLUMN control_period_s TO t_send_s;
            ALTER TABLE serv_energy_manager RENAME COLUMN query_period_s TO t_query_s;
            ALTER TABLE serv_energy_manager ADD COLUMN t_state_s REAL NOT NULL DEFAULT 0.2;
            UPDATE serv_energy_manager SET t_send_s=1,t_query_s=2;""")
        for key, blob in db.execute(
            "SELECT rowid,options FROM serv_energy_manager_mode"
        ).fetchall():
            db.execute(
                "UPDATE serv_energy_manager_mode SET options=? WHERE rowid=?",
                (blob + b"\x51" + bytes(8), key),
            )
        db.commit()
    original = old.read_bytes()
    for invalid in (None, -1, float("inf")):
        with pytest.raises(ValueError):
            migrate(old, new, control_period_s=invalid)
        assert not new.exists()
    migrate(old, new, control_period_s=0.2)
    assert old.read_bytes() == original
    with closing(sqlite3.connect(new)) as db:
        assert db.execute(
            "SELECT control_period_s,query_period_s FROM serv_energy_manager"
        ).fetchone() == (0.2, 2)
    with pytest.raises(FileExistsError):
        migrate(old, new, control_period_s=0.2)
    with pytest.raises(ValueError):
        migrate(new, tmp_path / "extra", control_period_s=1)


def test_invalid_schema_never_published(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.write_bytes(Path("tests/fixtures/worlds/em.sqlite3").read_bytes())
    with closing(sqlite3.connect(old)) as db:
        db.execute("CREATE TABLE unexpected (x TEXT)")
    with pytest.raises(ValueError, match="结构"):
        migrate(old, new)
    assert not new.exists()


@pytest.mark.parametrize(
    "service",
    [
        {"network_mode": "host"},
        {"ports": ["19443:443"]},
        {"ports": [{"published": 19443}]},
        {"ports": [{"host_ip": "0.0.0.0"}]},
        {"ports": [{"host_ip": "::"}]},
    ],
)
def test_reject_external_publication(service):
    with pytest.raises(ValueError):
        check({"services": {"dcems": service}})
    check({"services": {"dcems": {"ports": [{"host_ip": "127.0.0.1"}, {"host_ip": "::1"}]}}})


def test_offline_removal_preserves_sink_settings(tmp_path):
    old, new = tmp_path / "source", tmp_path / "result"
    old.write_bytes(Path("tests/fixtures/worlds/em.sqlite3").read_bytes())
    with closing(sqlite3.connect(old)) as db:
        expected = db.execute("SELECT * FROM serv_sink").fetchall()
        assert expected
        db.execute(
            "ALTER TABLE serv_sink ADD COLUMN snapshot_max_bytes INTEGER NOT NULL "
            "DEFAULT 1000 CHECK(snapshot_max_bytes>0)"
        )
    original = old.read_bytes()
    migrate(old, new)
    assert original == old.read_bytes()
    with closing(sqlite3.connect(new)) as db:
        assert db.execute("SELECT * FROM serv_sink").fetchall() == expected
        assert "snapshot_max_bytes" not in {
            r[1] for r in db.execute("PRAGMA table_info(serv_sink)")
        }
