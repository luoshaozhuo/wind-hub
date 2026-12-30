"""十赫兹历史验收的边界与反例，使用 AR340 首次取证的理论相位。"""

from datetime import UTC, datetime, timedelta

import pytest

from tests.e2e.reconcile import reconcile_fault_slots

pytestmark = [pytest.mark.unit, pytest.mark.functional]
START = datetime(2026, 12, 29, 5, 37, 49, 913228, tzinfo=UTC)
PERIOD = timedelta(milliseconds=100)


def sample(at, value):
    return {
        "time": at,
        "device_id": "WTG_SIM01",
        "point_id": "power",
        "quality": "GOOD",
        "value": value,
    }


def check(phase, changes, *, override=None):
    first = START + timedelta(microseconds=phase)
    truth = [sample(first + i * PERIOD, i) for i in range(-2, 102)]
    rows = [
        {**r, "time": r["time"] + timedelta(microseconds=shift)}
        for r in truth
        for shift in changes.get(r["value"], [0])
    ]
    if override:
        rows[2].update(override)
    return reconcile_fault_slots(
        truth,
        rows,
        anchor=first - PERIOD,
        start=START,
        end=START + 100 * PERIOD,
        max_time_error_seconds=0.020,
        relative_value_error=0,
    )


@pytest.mark.parametrize("phase", [127, 500, 1000, 5000, 20000, 50000, 90000, 99000])
def test_same_slots_despite_window_phase(phase):
    result = check(phase, {0: [-20000], 99: [20000]})
    assert result["matched"] == result["persisted_count"] == result["expected_slots"] == 100
    assert not result["duplicate_persisted"] and not result["off_grid"]


def test_first_slot_one_microsecond_before_left_boundary():
    result = check(127, {0: [-128]})
    assert result["matched"] == 100


def test_adjacent_slots_cannot_replace_missing_or_duplicate():
    missing = check(127, {0: []})
    assert missing["matched"] == 99 and len(missing["missing_slots"]) == 1
    duplicate = check(127, {0: [-128, 1]})
    assert duplicate["duplicate_persisted"] == 1 and duplicate["matched"] == 99
    late = check(127, {0: [-20001]})
    assert late["off_grid"] == 1 and late["matched"] == 99


def test_neighbor_jitter_into_wall_clock_window():
    result = check(127, {100: [-128]})
    assert result["matched"] == 100 and not result["off_grid"]


@pytest.mark.parametrize(
    "override",
    [
        {"quality": "BAD", "value": None},
        {"quality": "NOT_COLLECTED", "value": None},
        {"value": 99.0},
        {"device_id": "WTG_SIM02"},
        {"point_id": "other"},
    ],
)
def test_first_slot_requires_valid_source_identity_quality_and_value(override):
    result = check(127, {0: [-128]}, override=override)
    assert result["persisted_count"] == 100
    assert result["matched"] == 99 and result["missing"] == 1
    assert result["coverage_fraction"] < 1


def test_original_timestamp_and_fixed_slot_are_both_preserved():
    result = check(127, {0: [-128]})
    slot, observed, _, _ = result["slot_samples"][0]
    assert slot == (START + timedelta(microseconds=127)).isoformat()
    assert observed == (START - timedelta(microseconds=1)).isoformat()


def test_adjacent_model_steps_cannot_bypass_twenty_milliseconds():
    source = [sample(START + timedelta(milliseconds=ms), 42) for ms in (-27, 23)]
    result = reconcile_fault_slots(
        source,
        [sample(START, 42)],
        anchor=START - PERIOD,
        start=START,
        end=START + PERIOD,
        max_time_error_seconds=1,
        relative_value_error=0.005,
    )
    assert result["matched"] == 0 and result["missing"] == 1
    assert [v[1] for v in result["adjacent_source_steps"][0]["steps"]] == [27, -23]
