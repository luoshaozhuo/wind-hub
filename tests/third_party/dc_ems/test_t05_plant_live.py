"""T05 live admission and ten-turbine observation; no automatic-control writes."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any

import pytest

from tests.third_party.dc_ems.t05_capabilities import audit_seed
from tests.third_party.dc_ems.test_t04_unified_live import (
    BASE,
    TARGET_GRPC,
    _dcems_row,
    _gateway_read,
    _sample_scalar,
)

pytestmark = pytest.mark.skipif(
    os.environ.get("DCEMS_T05_LIVE") != "1"
    or os.environ.get("DCEMS_ALLOW_LOCAL_SMOKE") != "1"
    or os.environ.get("DCEMS_T05_MODE") in {"agc", "avc"},
    reason="NOT_RUN: T05-A read-only T04 baseline; use separate T05-B factory tests",
)


def _admission() -> dict[str, Any]:
    path = BASE / "server" / "data.json"
    assert path.is_file(), f"DCEMS isolated seed missing: {path}"
    return audit_seed(json.loads(path.read_text(encoding="utf-8")))


def _record(name: str, payload: dict[str, Any]) -> None:
    directory = BASE / "state" / "t05-evidence"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def test_t05_a_capability_admission_is_explicit() -> None:
    """Disabled or absent OEM plant controls are BLOCKED, not a false E2E PASS."""
    result = _admission()
    _record("capability-admission.json", result)
    assert result["status"] == "PREREQUISITES_PRESENT", (
        "T05 controller prerequisites are not available in this isolated root; "
        "complete OEM capability and auxiliary configuration review before actuation: "
        + "; ".join(result["issues"])
    )


def test_t05_a_ten_turbine_feedback_is_fresh() -> None:
    """Read-only observation confirms feedback; not plant-control execution."""
    observed: dict[str, dict[str, Any]] = {}
    for index in range(1, 11):
        device = f"WTG{index:02d}"
        point = _gateway_read(
            f"dcems-target-{index:02d}",
            TARGET_GRPC,
            ["sim_active_power", "sim_reactive_power", "wind_speed"],
            "WIND_HUB_DCE_TARGET_OPERATOR_TOKEN",
        )
        assert all(
            sample.quality == "GOOD" and sample.freshness == "CURRENT" for sample in point.values()
        )
        row = _dcems_row(device)
        assert row["com"] == "t", (device, row)
        observed[device] = {
            "gateway_active_power_w": _sample_scalar(point["sim_active_power"]),
            "gateway_reactive_power_var": _sample_scalar(point["sim_reactive_power"]),
            "dcems_active_power_kw": row["pow_act_kw"],
            "dcems_reactive_power_kvar": row["pow_react_kvar"],
            "dcems_timestamp": str(row["tm"]),
        }
    _record(
        "ten-turbine-feedback.json",
        {
            "checked_at": datetime.now(UTC).isoformat(),
            "data": observed,
            "automatic_control_verified": False,
        },
    )
    assert len(observed) == 10
