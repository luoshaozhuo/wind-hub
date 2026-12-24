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


def test_event_consumes_one_future_slot_without_catchup() -> None:
    clock = FixedSlotClock(anchor=10, period=2)
    assert clock.claim(now=10, busy=False)
    assert not clock.claim(now=10.99, busy=False, event=True)
    assert not clock.claim(now=11, busy=True, event=True)
    advanced = clock.claim(now=11, busy=False, event=True)
    assert advanced and advanced.index == 1 and advanced.early
    assert not clock.claim(now=11.5, busy=False, event=True)
    assert not clock.claim(now=12, busy=False)
    assert clock.due_after(now=12) == 14
    periodic = clock.claim(now=14, busy=False)
    assert periodic and periodic.index == 2 and periodic.missed_before == 0
