"""Independent unit and optional real OEM AVC feedback verification."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from tests.third_party.dc_ems.t05_avc_feedback import (
    audit_observation,
    evaluate_avc_feedback,
)

pytestmark = pytest.mark.unit


def test_reactive_feedback_is_distinguished_from_active() -> None:
    assert evaluate_avc_feedback(201.0, 200.0, 900.0) == "PASS"
    assert evaluate_avc_feedback(900.0, 200.0, 900.0) == "P5_SUSPECT"
    assert evaluate_avc_feedback(500.0, 200.0, 900.0) == "FAIL"


def test_nan_feedback_is_not_pass() -> None:
    assert evaluate_avc_feedback(float("nan"), 200.0, 900.0) == "FAIL"
    with pytest.raises(ValueError, match="tolerance_kvar"):
        evaluate_avc_feedback(200.0, 200.0, 900.0, tolerance_kvar=0)


@pytest.mark.skipif(
    os.environ.get("DCEMS_T05_LIVE") != "1" or os.environ.get("DCEMS_T05_MODE") != "avc",
    reason="NOT_RUN: separately enabled live AVC run required",
)
def test_vendor_avc_feedback_is_independently_verified() -> None:
    """A missing OEM FactoryPoint observation is explicitly NOT_VERIFIED."""
    root = Path(__file__).resolve().parents[3]
    base = Path(os.environ.get("DCEMS_T05_ROOT", str(root / "run" / "dcems-t05")))
    path = base / "state" / "t05-control-evidence" / "avc-feedback-observation.json"
    if not path.is_file():
        pytest.skip("NOT_VERIFIED: no genuine OEM FactoryPoint feedback API evidence")
    assert audit_observation(path) == "PASS", "P-5: AVC feedback does not reflect reactive"
