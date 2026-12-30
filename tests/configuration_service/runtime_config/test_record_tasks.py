"""发布使用原配置库，历史映射不得被后续修改覆盖。"""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.record_tasks import manage
from contracts.configuration_pb2 import RecordTaskRequest
from core.configuration.record_catalog import Catalog, history

pytestmark = [pytest.mark.module, pytest.mark.reliability]


def test_record_settings(tmp_path: Path) -> None:
    db = tmp_path / "config.sqlite3"
    db.write_bytes(Path("deploy/windhub_configuration.sqlite3").read_bytes())
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("update dev_farm set enabled=1 where id=?", ("farm-a",))
        conn.commit()
    initial = manage(db, tmp_path, RecordTaskRequest(farm_id="farm-a"))
    assert len(initial.tasks) == 6 and not any(
        t.settings.enabled or t.settings.store for t in initial.tasks
    )
    change = RecordTaskRequest(
        farm_id="farm-a", role="commander", store=True, expected_revision=initial.revision
    )
    changed = manage(db, tmp_path, change)
    assert changed.revision != initial.revision
    with pytest.raises(ValueError):
        manage(db, tmp_path, change)
    task = Catalog.load(tmp_path).tasks[1]
    assert task.store and not task.enabled
    change.expected_revision = changed.revision
    change.axes["p"] = 1
    change.enabled = True
    manage(db, tmp_path, change)
    assert history(tmp_path, task.layout().key) == task.layout()
    assert Catalog.load(tmp_path).tasks[1].layout().key != task.layout().key
    with pytest.raises(ValueError):
        manage(db, tmp_path, RecordTaskRequest(farm_id="simulation"))
