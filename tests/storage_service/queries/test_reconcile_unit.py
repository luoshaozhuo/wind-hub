"""Proof that reliable data reconciliation cannot reuse or duplicate a row."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from tests.e2e.reconcile import reconcile_persisted

pytestmark = [pytest.mark.unit, pytest.mark.functional]

ORIGIN = datetime(2026, 12, 2, tzinfo=UTC)


def sample(t: int, value: float, *, device: str = "WTG01") -> dict[str, Any]:
    return {
        "device_id": device,
        "point_id": "active_power",
        "quality": "GOOD",
        "time": ORIGIN + timedelta(milliseconds=t),
        "value": value,
    }


def test_identical_truth_and_rows_have_full_coverage() -> None:
    original = [sample(100, 450.0), sample(200, 451.0), sample(300, 452.0)]
    result = reconcile_persisted(
        original,
        list(reversed(original)),
        max_time_error_seconds=0.025,
        relative_value_error=0.001,
    )
    assert result["matched"] == 3
    assert result["missing"] == 0
    assert result["duplicate_persisted"] == 0
    assert result["coverage_fraction"] == 1.0


def test_one_persisted_sample_cannot_satisfy_three_source_records() -> None:
    truth = [sample(100, 450.0), sample(200, 450.0), sample(300, 450.0)]
    result = reconcile_persisted(
        truth,
        [sample(200, 450.0)],
        max_time_error_seconds=0.2,
        relative_value_error=0.01,
    )
    assert result["matched"] == 1
    assert result["missing"] == 2


def test_storage_duplicates_cannot_inflate_coverage() -> None:
    row = sample(100, 450.0)
    result = reconcile_persisted(
        [row],
        [row, row, row],
        max_time_error_seconds=0.02,
        relative_value_error=0.01,
    )
    assert result["matched"] == 1
    assert result["duplicate_persisted"] == 2
    assert result["persisted_count"] == 1


@pytest.mark.parametrize(
    "incorrect",
    [
        sample(100, 450, device="WTG02"),
        {**sample(100, 450), "point_id": "reactive_power"},
        {**sample(100, 450), "quality": "BAD"},
        sample(200, 450),
        sample(100, 600),
    ],
)
def test_identity_quality_time_and_value_are_all_required(incorrect: dict[str, Any]) -> None:
    result = reconcile_persisted(
        [sample(100, 450)],
        [incorrect],
        max_time_error_seconds=0.025,
        relative_value_error=0.01,
    )
    assert result["matched"] == 0
    assert result["missing"] == 1


def test_tolerance_must_be_bounded() -> None:
    with pytest.raises(ValueError, match="time tolerance"):
        reconcile_persisted(
            [sample(0, 1)],
            [sample(0, 1)],
            max_time_error_seconds=5,
            relative_value_error=0.01,
        )


def test_int_manifest_storage_tolerance_matches_strict_reconciliation() -> None:
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    manifest = json.loads(
        (root / "tests/cross_module/manifest.example.json").read_text(encoding="utf-8")
    )
    segments = manifest["segments"]
    for variant in segments["XMOD-TC-003-01"]["protocols"].values():
        assert 0 <= variant["tolerance"]["seconds"] <= 1
    for variant in segments["XMOD-TC-001-01"]["protocols"].values():
        assert variant["tolerance"]["seconds"] <= 3


@pytest.mark.parametrize("variant", ["ok", "duplicate", "missing", "off_grid", "late"])
def test_storage_level_uses_all_acquisition_slots(variant: str) -> None:
    from tests.e2e.reconcile import reconcile_fault_slots

    dg = [sample(i + (21 if variant == "late" else 0), 42) for i in range(0, 10000, 50)]
    rows = [sample(i, 42) for i in range(0, 10000, 100)]
    if variant == "duplicate":
        rows.append(rows[0])
    elif variant == "missing":
        rows.pop()
    elif variant == "off_grid":
        rows.append(sample(25, 42))
    result = reconcile_fault_slots(
        dg,
        rows,
        anchor=ORIGIN - timedelta(milliseconds=100),
        start=ORIGIN,
        end=ORIGIN + timedelta(seconds=10),
        max_time_error_seconds=0.02,
        relative_value_error=0.005,
    )
    assert result["expected_slots"] == 100
    assert (
        result["matched"]
        == {"ok": 100, "duplicate": 99, "missing": 99, "off_grid": 100, "late": 0}[variant]
    )
    assert result["off_grid"] == int(variant == "off_grid")
    assert result["duplicate_persisted"] == int(variant == "duplicate")


@pytest.mark.parametrize("fault", ["none", "lost", "duplicate", "late", "wrong", "shift"])
def test_acquired_slots_require_exact_sample(fault: str) -> None:
    from tests.e2e.reconcile import reconcile_fault_slots

    acquired = [sample(i, 42) for i in range(0, 10000, 100)]
    rows = [dict(x) for x in acquired]
    dg = [sample(i, 42) for i in range(-27, 10000, 50)]
    if fault == "lost":
        acquired.pop()
    if fault == "duplicate":
        acquired.append(acquired[0])
    if fault == "late":
        acquired[0] = sample(21, 42)
    if fault == "wrong":
        rows[0]["value"] = 44
    if fault == "shift":
        rows[0]["time"] += timedelta(microseconds=1)

    def compare() -> int:
        result = reconcile_fault_slots(
            dg,
            rows,
            acquired=acquired,
            anchor=ORIGIN - timedelta(milliseconds=100),
            start=ORIGIN,
            end=ORIGIN + timedelta(seconds=10),
            max_time_error_seconds=0.02,
            relative_value_error=0.005,
        )
        return int(result["matched"])

    if fault in {"lost", "duplicate", "late"}:
        with pytest.raises(AssertionError):
            compare()
    else:
        assert compare() == (100 if fault == "none" else 99)
