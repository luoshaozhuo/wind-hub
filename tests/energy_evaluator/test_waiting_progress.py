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


def test_persisted_tail_can_catch_moving_scan(tmp_path: Path) -> None:
    """持续落后两秒时，先补齐上次待定边界，下一轮继续向前扫描。"""
    history = Mock()
    with closing(Ledger(tmp_path / "lag")) as ledger:
        scanner, binding = setup(ledger, history)
        now = 90_000_000
        job = scanner.schedule(binding, source, dev, now)[0]
        history.measurements.return_value = [r for r in data() if r[0] <= job.right - 2_000_000]
        scanner.run(job, now)
        assert job.task_state.reason == "PENDING:WATERMARK"
        later = now + 3_000_000
        retry = scanner.schedule(binding, source, dev, later)[0]
        assert retry.right == job.right
        history.measurements.return_value = [r for r in data() if r[0] <= job.right + 1_000_000]
        scanner.run(retry, later)
        assert retry.task_state.watermark_ms == job.right // 1000
        assert scanner.schedule(binding, source, dev, later + 1_000_000)[0].right > job.right


def test_old_minute_cannot_replace_current_wait_reason(tmp_path: Path) -> None:
    history = Mock()
    with closing(Ledger(tmp_path / "repair")) as ledger:
        scanner, binding = setup(ledger, history)
        job = scanner.schedule(binding, source, dev, 121000000)[0]
        history.measurements.return_value = []
        scanner.run(job, 121000000)
        current, old = scanner.schedule(binding, source, dev, 181000000)
        history.measurements.return_value = [r for r in data() if r[0] < 160000000]
        scanner.run(current, 181000000)
        assert current.task_state.reason == "PENDING:WATERMARK"
        history.measurements.return_value = []
        scanner.run(old, 181000000)
        assert current.task_state.reason == "PENDING:WATERMARK"
