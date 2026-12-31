"""规模工况只允许同设备、同源微秒、同列有效点计入覆盖。"""

from __future__ import annotations

import pytest

from tests.e2e.capacity_coverage import reconcile

pytestmark = [pytest.mark.functional, pytest.mark.module]
GOOD = bytes([1]) * 500
ROW = ["WTG_CAP001", 123, "55" * 125]


def test_duplicates_and_unrelated_times_do_not_cover_missing_batches() -> None:
    source = {123: GOOD, 124: GOOD}
    result = reconcile("WTG_CAP001", source, [ROW, ROW, [ROW[0], 125, ROW[2]]], 1000, 100, 200)
    assert result == {
        "source_points": 1000,
        "matched_points": 500,
        "credited_points": 500,
        "extra_batches": 1,
    }


def test_quality_requires_same_source_and_terminal_column() -> None:
    source = {123: bytes([0]) + GOOD[1:]}
    result = reconcile("WTG_CAP001", source, [[ROW[0], 123, "51" + "55" * 124]], 500, 100, 200)
    assert result["matched_points"] == 498


@pytest.mark.parametrize(
    "bad",
    [
        ["other", 123, ROW[2]],
        [ROW[0], 200, ROW[2]],
        [ROW[0], 99, ROW[2]],
        [ROW[0], 123, "ff" * 125],
        [ROW[0], 124, "55"],
    ],
)
def test_invalid_evidence_rejected(bad: list[object]) -> None:
    with pytest.raises(AssertionError):
        reconcile("WTG_CAP001", {123: GOOD}, [ROW, bad], 500, 100, 200)


@pytest.mark.parametrize(("count", "seconds"), [(30, 120), (100, 180)])
def test_frozen_drain_deadline(count: int, seconds: int) -> None:
    from tests.support.qualification_vendor import capacity_drain_seconds

    assert capacity_drain_seconds(count) == seconds
