"""T05 physical-fault recovery: trip a single simulated WTG, restore Generation.

Run *after* normal T05 AGC/AVC and network recovery tests, on an isolated
AGC root. A cut-out fault is intentionally sticky until Generation restart.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime

import pytest

from tests.third_party.dc_ems.test_t04_unified_live import (
    _gateway_read,
    _sample_scalar,
)
from tests.third_party.dc_ems.test_t05_factory_control_live import BASE, _cli

pytestmark = pytest.mark.skipif(
    os.environ.get("DCEMS_T05_LIVE") != "1"
    or os.environ.get("DCEMS_T05_ALLOW_CONTROL") != "1"
    or os.environ.get("DCEMS_ALLOW_LOCAL_SMOKE") != "1"
    or os.environ.get("DCEMS_T05_MODE") != "agc"
    or os.environ.get("DCEMS_T05_FAILURE_TESTS") != "1",
    reason="NOT_RUN: separate opt-in T05 physical trip/restart test required",
)

DEVICE = "WTG03"


def _fault(device: str) -> bool:
    number = int(device[-2:])
    project = os.environ.get("DCEMS_T05_COMPOSE_PROJECT", "dcems-t05")
    result = subprocess.run(
        [
            "docker",
            "exec",
            f"{project}-dc-ems-db-1",
            "psql",
            "-U",
            "postgres",
            "-d",
            "dcems_smoke",
            "-t",
            "-A",
            "-c",
            ("SELECT ems_fault_state FROM " f"data.d_wtg{number:02d} ORDER BY tm DESC LIMIT 1;"),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr
    value = result.stdout.strip()
    assert value in {"t", "f"}, (device, value)
    return value == "t"


def _gateway_fault(device: str) -> bool:
    number = int(device[-2:])
    point = _gateway_read(
        f"dcems-target-{number:02d}",
        "127.0.0.1:52074",
        ["device_fault_active"],
        "WIND_HUB_DCE_TARGET_OPERATOR_TOKEN",
    )["device_fault_active"]
    assert point.freshness == "CURRENT" and point.quality == "GOOD", point
    value = _sample_scalar(point)
    assert type(value) is bool
    return value


def _until(predicate: Callable[[], bool], timeout_s: float, message: str) -> None:
    deadline = time.monotonic() + timeout_s
    last_observation = ""
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except AssertionError as exc:
            # A just-restarted Generation may briefly have no CURRENT sample.
            last_observation = str(exc)
        time.sleep(1.0)
    raise AssertionError(f"{message}; last observation: {last_observation}")


def _reset_generation(old_generation: str) -> str:
    """Recreate all ten physical wind turbines after the sticky trip."""
    _cli("data-generator", "stop", old_generation, "--yes")
    started = _cli("data-generator", "start", "t05-unified-ten", "--yes")
    generation = str(started["data"]["generation_id"])
    assert generation and generation != old_generation
    file = BASE / "state" / "generation-id.txt"
    file.write_text(generation, encoding="utf-8")
    for index in range(1, 11):
        device_id = f"WTG{index:02d}"
        for point, value, label in (
            ("active_power_setpoint", "50000", "safe-setpoint"),
            ("control_mode", "1", "local-control"),
        ):
            _cli(
                "data-generator",
                "variables",
                "update",
                "--generation-id",
                generation,
                "--device-id",
                device_id,
                "--request-id",
                f"t05-d-{device_id}-{label}",
                "--point-id",
                point,
                "--value",
                value,
                "--yes",
            )
    return generation


def test_t05_d_one_physical_cutout_and_generation_recovery() -> None:
    """WTG03 cut-out must not corrupt nine peers, then all ten recover."""
    generation_file = BASE / "state" / "generation-id.txt"
    old_generation = generation_file.read_text(encoding="utf-8").strip()
    assert old_generation
    assert not _gateway_fault(DEVICE)
    injected = False
    try:
        _cli(
            "data-generator",
            "variables",
            "update",
            "--generation-id",
            old_generation,
            "--device-id",
            DEVICE,
            "--request-id",
            "t05-d-wtg03-cutout",
            "--point-id",
            "wind_speed_mean",
            "--value",
            "26",
            "--yes",
        )
        injected = True
        _until(
            lambda: _gateway_fault(DEVICE),
            65,
            "WTG03 did not report physical fault through Gateway1",
        )
        _until(
            lambda: _fault(DEVICE),
            45,
            "WTG03 fault did not reach original DCEMS",
        )
        for index in range(1, 11):
            if index != 3:
                assert not _gateway_fault(f"WTG{index:02d}"), index
    finally:
        if injected:
            _reset_generation(old_generation)

    _until(
        lambda: not _gateway_fault(DEVICE),
        75,
        "WTG03 did not clear sticky physical trip after Generation restart",
    )
    _until(
        lambda: not _fault(DEVICE),
        45,
        "DCEMS did not observe recovery of WTG03 physical fault",
    )
    for index in range(1, 11):
        assert not _gateway_fault(f"WTG{index:02d}"), index
    evidence = {
        "at": datetime.now(UTC).isoformat(),
        "injected_device": DEVICE,
        "wind_speed_mean_m_s": 26,
        "original_generation": old_generation,
        "recovery_generation": generation_file.read_text(encoding="utf-8").strip(),
        "other_nine_isolated": True,
        "dcems_fault_transition": ["f", "t", "f"],
        "post_recovery_automatic_dispatch": "NOT_VERIFIED_IN_THIS_TEST",
        "no_vendor_modification": True,
    }
    path = BASE / "state" / "t05-reliability-evidence" / "physical-cutout-recovery.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
