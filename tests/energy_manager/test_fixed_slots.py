"""固定时槽调度的不可重入与跳槽语义。"""

from __future__ import annotations

import pytest

from energy_manager.domain.services.fixed_slots import FixedSlotClock

pytestmark = [pytest.mark.module, pytest.mark.functional]


def test_absolute_slot_and_no_duplicate_claim() -> None:
    clock = FixedSlotClock(anchor=10.0, period=0.5)
    assert clock.claim(now=9.9, busy=False) is None
    first = clock.claim(now=10.0, busy=False)
    assert first is not None
    assert first.index == 0
    assert first.deadline == 10.5
    assert clock.claim(now=10.1, busy=False) is None
    assert clock.due_after(now=10.1) == 10.5


def test_busy_and_overdue_slots_are_skipped() -> None:
    clock = FixedSlotClock(anchor=0.0, period=1.0)
    assert clock.claim(now=0.0, busy=False) is not None
    assert clock.claim(now=3.1, busy=True) is None
    assert clock.missed_slots == 3
    assert clock.claim(now=3.5, busy=False) is None
    result = clock.claim(now=4.0, busy=False)
    assert result is not None
    assert result.index == 4
    assert result.missed_before == 0
    assert clock.due_after(now=4.5) == 5.0


def test_late_first_poll_only_claims_latest_slot() -> None:
    clock = FixedSlotClock(anchor=0, period=1)
    result = clock.claim(now=5.2, busy=False)
    assert result is not None
    assert result.index == 5
    assert result.missed_before == 5


@pytest.mark.parametrize("period", [0, -1, float("nan"), float("inf")])
def test_reject_invalid_period(period: float) -> None:
    with pytest.raises(ValueError):
        FixedSlotClock(anchor=0, period=period)


def test_early_wake_cannot_consume_future_slot() -> None:
    clock = FixedSlotClock(anchor=10, period=2)
    assert clock.claim(now=10, busy=False)
    assert not clock.claim(now=10.99, busy=False)
    assert not clock.claim(now=11, busy=True)
    assert not clock.claim(now=11.5, busy=False)
    assert clock.claim(now=12, busy=False)
    assert clock.due_after(now=12) == 14
    periodic = clock.claim(now=14, busy=False)
    assert periodic and periodic.index == 2 and periodic.missed_before == 0


def test_publish_crossing_boundary_wakes_without_skipping_live_slot():
    clock = FixedSlotClock(anchor=10, period=0.2)
    assert clock.claim(now=10.01, busy=False).index == 0
    assert clock.due_after(now=10.21) == 10.21
    live = clock.claim(now=10.21, busy=False)
    assert live.index == 1 and live.missed_before == 0
    assert clock.due_after(now=10.83) == 10.83
    late = clock.claim(now=10.83, busy=False)
    assert late.index == 4 and late.missed_before == 2
    assert clock.claim(now=10.84, busy=False) is None
