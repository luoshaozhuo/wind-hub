"""任务等待、同代覆盖及重启后的进度恢复。"""

from contextlib import closing
from pathlib import Path
from unittest.mock import Mock

import pytest

from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger
from tests.energy_evaluator.test_storage_scan import data, dev, setup, source

pytestmark = [pytest.mark.module, pytest.mark.functional]


def test_waiting_reason_and_revalidated_progress(tmp_path: Path) -> None:
    """未完成覆盖给出原因，重启复查同一完整区间时恢复水位而不制造修订。"""
    history = Mock()
    with closing(Ledger(tmp_path / "db")) as ledger:
        scanner, binding = setup(ledger, history)
        job = scanner.schedule(binding, source, dev, 181000000)[0]
        history.measurements.return_value = []
        scanner.run(job, 181000000)
        assert job.task_state.state == "WAITING"
        assert job.task_state.reason == "NO_DATA:EMPTY_RANGE"
        assert job.task_state.watermark_ms is None
        history.measurements.return_value = list(data())
        scanner.run(job, 182000000)
        assert job.task_state.state == "RUNNING"
        assert not job.task_state.reason
        restarted, plan = setup(ledger, history)
        retry = restarted.schedule(plan, source, dev, 490000000)[-1]
        assert retry.left == job.left
        restarted.run(retry, 490000000)
        assert retry.task_state.watermark_ms == job.right // 1000
        assert ledger.db.execute("SELECT COUNT(*) FROM ee_revision").fetchone()[0] == 1
