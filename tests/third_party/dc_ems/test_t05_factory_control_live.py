"""T05-B true OEM FACTORY AGC/AVC control, not manual setParam replay.

Each controller gets an isolated run. A passing result requires ten distinct
Modbus FC16 writes, Commander confirmations, DG APPLIED, and real feedback.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import grpc
import pytest

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.third_party.dc_ems.prepare_t05_dcems_seed import audit_mode
from tests.third_party.dc_ems.test_t04_unified_live import (
    _events,
    _gateway_read,
    _sample_scalar,
)

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(os.environ.get("DCEMS_T05_ROOT", str(ROOT / "run" / "dcems-t05")))
EXPECTED_COUNT = 10

pytestmark = pytest.mark.skipif(
    os.environ.get("DCEMS_T05_LIVE") != "1"
    or os.environ.get("DCEMS_T05_ALLOW_CONTROL") != "1"
    or os.environ.get("DCEMS_ALLOW_LOCAL_SMOKE") != "1",
    reason="NOT_RUN: explicit T05 live, local smoke and control opt-in required",
)


def _mode() -> str:
    return os.environ.get("DCEMS_T05_MODE", "agc")


def _cli(*args: str) -> dict[str, Any]:
    env = {
        **os.environ,
        "PYTHONPATH": f"{ROOT / 'src'}:{ROOT}",
        "WIND_HUB_DEPLOYMENT_ID": "dcems-t05",
        "WIND_HUB_DEPLOYMENT_VERSION": "1.0.0",
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "cli.main",
            "--config",
            str(BASE / "state" / "cli.yaml"),
            *args,
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    if result.returncode != 0:
        raise AssertionError(f"CLI {args} failed: {result.stderr[:200]}")
    return cast(dict[str, Any], json.loads(result.stdout))


def _database_row(device: str) -> tuple[float, float]:
    number = int(device[3:])
    result = subprocess.run(
        [
            "docker",
            "exec",
            f"{os.environ.get('DCEMS_T05_COMPOSE_PROJECT', 'dcems-t05')}-dc-ems-db-1",
            "psql",
            "-U",
            "postgres",
            "-d",
            "dcems_smoke",
            "-t",
            "-A",
            "-F",
            "|",
            "-c",
            (
                "SELECT ems_pow_act, ems_pow_react FROM "
                f"data.d_wtg{number:02d} ORDER BY tm DESC LIMIT 1;"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr
    values = result.stdout.strip().split("|")
    assert len(values) == 2 and all(values), (device, values)
    return float(values[0]), float(values[1])


def _frames() -> list[dict[str, Any]]:
    path = BASE / "state" / "modbus-frames.jsonl"
    assert path.is_file(), path
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _execution_applied(command_id: str) -> bool:
    token = os.environ["WIND_HUB_E2E_GATEWAY_GENERATOR_TOKEN"]
    generation_id = (BASE / "state" / "generation-id.txt").read_text().strip()
    channel = grpc.insecure_channel("127.0.0.1:52061")
    try:
        result = dg_rpc.DataGeneratorServiceStub(channel).GetInputExecution(
            dg.GetInputExecutionRequest(
                generation_id=generation_id,
                request_id=command_id,
            ),
            metadata=(("authorization", f"Bearer {token}"),),
            timeout=5,
        )
        return result.state == "APPLIED" and result.effective_step > 0
    finally:
        channel.close()


def _write_evidence(name: str, result: dict[str, Any]) -> None:
    directory = BASE / "state" / "t05-control-evidence"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _evaluate(mode: str) -> None:
    assert _mode() == mode, "separate AGC and AVC runtime roots are required"
    seed = json.loads((BASE / "server" / "data.json").read_text(encoding="utf-8"))
    admission = audit_mode(seed, mode)
    assert admission["status"] == "PREREQUISITES_PRESENT", admission["issues"]
    address = 41557 if mode == "agc" else 41555
    point_id = "active_power_setpoint" if mode == "agc" else "reactive_power_setpoint"
    target = 900.0 if mode == "agc" else 200.0
    observed_commands: dict[str, dict[str, Any]] = {}
    seen_events: set[str] = set()
    end = time.monotonic() + 150
    while time.monotonic() < end:
        for event in _events():
            if event.event_id in seen_events:
                continue
            marker = "protocol write event "
            if marker not in event.message:
                continue
            request_id = event.message.split(marker, 1)[1].strip()
            result = _cli("commander", "request-result", request_id)
            data = result.get("data", {})
            if data.get("state") not in {"SUCCEEDED", "FAILED", "UNKNOWN", "INTERRUPTED"}:
                continue
            seen_events.add(event.event_id)
            if data.get("state") != "SUCCEEDED" or data.get("io_settled") is not True:
                continue
            for command in data.get("commands", []):
                command_id = str(command["command_id"])
                outcome = _cli("commander", "result", command_id).get("data", {})
                device_id = str(outcome.get("device_id", ""))
                if (
                    outcome.get("point_id") != point_id
                    or device_id not in {f"WTG{n:02d}" for n in range(1, 11)}
                    or outcome.get("outcome") != "CONFIRMED_SUCCESS"
                ):
                    continue
                if not _execution_applied(command_id):
                    continue
                observed_commands[device_id] = {
                    "command_id": command_id,
                    "request_id": request_id,
                    "outcome": "CONFIRMED_SUCCESS",
                    "dg_applied": True,
                }
        writes = {
            int(frame["listen_port"]) - 15321 + 1
            for frame in _frames()
            if frame["function"] == 16 and frame["address"] == address
        }
        if len(observed_commands) == EXPECTED_COUNT and writes == set(range(1, 11)):
            break
        time.sleep(2.0)

    feedback: dict[str, dict[str, float]] = {}
    for number in range(1, 11):
        device = f"WTG{number:02d}"
        sample = _gateway_read(
            f"dcems-target-{number:02d}",
            "127.0.0.1:52074",
            ["sim_active_power", "sim_reactive_power"],
            "WIND_HUB_DCE_TARGET_OPERATOR_TOKEN",
        )
        field = "sim_active_power" if mode == "agc" else "sim_reactive_power"
        assert sample[field].quality == "GOOD" and sample[field].freshness == "CURRENT"
        dcems_active, dcems_reactive = _database_row(device)
        observed = dcems_active if mode == "agc" else dcems_reactive
        gateway = float(_sample_scalar(sample[field])) * 0.001
        feedback[device] = {
            "dcems_kw_or_kvar": observed,
            "gateway_kw_or_kvar": gateway,
            "absolute_difference": abs(observed - gateway),
        }
    total = sum(item["dcems_kw_or_kvar"] for item in feedback.values())
    evidence = {
        "at": datetime.now(UTC).isoformat(),
        "mode": mode,
        "factory_target_kw_or_kvar": target,
        "commands": observed_commands,
        "fc16_devices": sorted(writes),
        "fc16_address": address,
        "feedback": feedback,
        "plant_total_kw_or_kvar": total,
        "automatic_control_verified": len(observed_commands) == EXPECTED_COUNT
        and writes == set(range(1, 11)),
        "avc_feedback_p5": "NOT_VERIFIED_VENDOR_OPEN" if mode == "avc" else "NOT_APPLICABLE",
        "note": "No manual DCEMS setParam calls are used to trigger commands.",
    }
    _write_evidence(f"factory-{mode}.json", evidence)
    assert len(observed_commands) == EXPECTED_COUNT, observed_commands
    assert writes == set(range(1, 11)), writes
    for device, row in feedback.items():
        assert row["absolute_difference"] <= 50.0, (device, row)
    # The OEM allocator may impose active ramp / reactive clamp limits.
    # Record the physical aggregate; do not substitute register readback as feedback.
    assert total == pytest.approx(target, abs=150.0), (total, target)


def test_t05_b_factory_agc_ten_physical_turbines() -> None:
    if _mode() != "agc":
        pytest.skip("NOT_RUN: separate AGC seed and run required")
    _evaluate("agc")


def test_t05_b_factory_avc_ten_physical_turbines() -> None:
    if _mode() != "avc":
        pytest.skip("NOT_RUN: separate AVC seed and run required")
    _evaluate("avc")
