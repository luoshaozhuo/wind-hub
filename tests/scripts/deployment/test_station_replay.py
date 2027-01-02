"""固定计量窗口的逐机历史预检。"""

from unittest.mock import Mock

import pytest

from energy_evaluator.application.use_cases.replay import bounds
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger
from scripts.deployment import station_replay as replay
from tests.energy_evaluator.test_storage_scan import setup, source

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.fixture
def sample(tmp_path):
    _, b = setup(Ledger(tmp_path / "ledger"), Mock(), gap_ms=300)
    left, right = 60000000, 660000000
    first, last = bounds(b.plan, left, right)
    rows = [
        (t, dict.fromkeys(b.plan.signals.values(), 1.0), "ref") for t in range(first, last, 100000)
    ]
    return (Mock(), [(b, source)], left, right), rows


@pytest.mark.parametrize(
    "case", ["NO_DATA", "PENDING_TAIL", "BAD_QUALITY", "MISSING_PREDECESSOR", "SAMPLE_GAP", "READY"]
)
def test_hold(sample, monkeypatch, case):
    args, rows = sample
    if case == "NO_DATA":
        rows.clear()
    if case == "PENDING_TAIL":
        del rows[-6:]
    if case == "BAD_QUALITY":
        rows[4][1][next(iter(rows[4][1]))] = None
    if case == "MISSING_PREDECESSOR":
        del rows[:5]
    if case == "SAMPLE_GAP":
        del rows[5:9]
    monkeypatch.setattr(replay, "read", Mock(return_value=rows))
    assert replay.wait_history(*args, timeout_s=0)[0].status == case


def test_wait_fixed(sample, monkeypatch):
    args, rows = sample
    read = Mock(side_effect=[rows[:-6], rows])
    monkeypatch.setattr(replay, "read", read)
    result = replay.wait_history(*args, timeout_s=2, interval_s=0.001)
    assert result[0].status == "READY"
    assert read.call_count == 2 and read.call_args_list[0] == read.call_args_list[1]
    with pytest.raises(ValueError):
        replay.wait_history(*args, timeout_s=float("nan"))


def test_cold_discovery_includes_truncation_and_missing_tail() -> None:
    from energy_evaluator.domain.services.response import Sample, StepRule

    rule = StepRule(
        1000, 21000, 20000, 20000, 500, 500, 300, 100000, 1000, 1000, 2000, 5, 15, 0.1, 0.1
    )
    rows = [Sample(i * 100000, 200000.0 if 10 <= i < 100 else 0.0, 0.0, 10.0) for i in range(226)]
    assert replay.discover_steps(rows, rule, 0, 22000000) == {
        1000000: "TRUNCATED",
        10000000: "PENDING_TAIL",
    }
    assert replay.discover_steps(rows, rule, 0, 1000000) == {}
    with pytest.raises(ValueError):
        replay.discover_steps(rows[::-1], rule, 0, 22000000)
