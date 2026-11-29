"""Compare independent AVC feedback evidence without trusting vendor feedback labels."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Literal

FeedbackStatus = Literal["PASS", "P5_SUSPECT", "FAIL"]


def evaluate_avc_feedback(
    observed_kvar: float,
    reactive_reference_kvar: float,
    active_reference_kw: float,
    *,
    tolerance_kvar: float = 25.0,
) -> FeedbackStatus:
    """Detect the known OEM active/reactive feedback substitution.

    The active reference is a *diagnostic* discriminator only: its different
    physical dimension must never be treated as a valid reactive setpoint.
    """
    values = (observed_kvar, reactive_reference_kvar, active_reference_kw)
    if not all(math.isfinite(value) for value in values):
        return "FAIL"
    if not math.isfinite(tolerance_kvar) or tolerance_kvar <= 0:
        raise ValueError("tolerance_kvar must be finite and positive")
    if abs(observed_kvar - reactive_reference_kvar) <= tolerance_kvar:
        return "PASS"
    if (
        abs(observed_kvar - active_reference_kw) <= tolerance_kvar
        and abs(active_reference_kw - reactive_reference_kvar) > 2 * tolerance_kvar
    ):
        return "P5_SUSPECT"
    return "FAIL"


def audit_observation(path: Path) -> FeedbackStatus:
    """The observation must come from a *real* OEM feedback read, not a mock."""
    record = json.loads(path.read_text(encoding="utf-8"))
    if record.get("source") != "dcems-live-factory-point":
        raise ValueError("AVC feedback requires DCEMS live FactoryPoint evidence")
    return evaluate_avc_feedback(
        float(record["emsAvcFeedback_kvar"]),
        float(record["reactive_reference_kvar"]),
        float(record["active_reference_kw"]),
    )
