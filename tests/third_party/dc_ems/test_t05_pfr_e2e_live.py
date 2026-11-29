"""T05-C genuine OEM PFR industrial target -> ten physical WTG closed loop.

PFR is activated only after independent Proface input proof. The external
target enters via the released OEM Modbus slave, not Web, SQL or cache.
"""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import grpc
import pytest
from pymodbus.client import ModbusTcpClient

from contracts import industrial_gateway_pb2 as gateway
from contracts import industrial_gateway_pb2_grpc as gateway_rpc
from contracts.scalar_codec import encode_scalar
from tests.third_party.dc_ems.t05_pfr_proface_candidate import (
    PROFACE_PORT,
    TARGET_REGISTER,
    validate_industrial_proof,
)
from tests.third_party.dc_ems.test_t04_unified_live import (
    _events,
    _gateway_read,
    _sample_scalar,
)
from tests.third_party.dc_ems.test_t05_factory_control_live import (
    BASE,
    _cli,
    _database_row,
    _execution_applied,
    _frames,
    _write_evidence,
)
from tests.third_party.dc_ems.test_t05_pfr_proface_live import (
    _wait_for_factory_update,
    _words_cdab,
)

PFR_TARGET_KW = 950.0
EXPECTED = {f"WTG{i:02d}" for i in range(1, 11)}
pytestmark = pytest.mark.skipif(
    os.environ.get("DCEMS_T05_MODE") != "pfr"
    or os.environ.get("DCEMS_T05_LIVE") != "1"
    or os.environ.get("DCEMS_T05_ALLOW_CONTROL") != "1"
    or os.environ.get("DCEMS_T05_PFR_PROFACE_PILOT") != "1"
    or os.environ.get("DCEMS_ALLOW_LOCAL_SMOKE") != "1",
    reason="NOT_RUN: isolated PFR mode plus real OEM Proface proof required",
)


def _mode_owner() -> (
    tuple[grpc.Channel, gateway_rpc.IndustrialGatewayServiceStub, str, tuple[tuple[str, str], ...]]
):
    """Acquire a separate lease on the PFR device-mode bit."""
    channel = grpc.insecure_channel("127.0.0.1:52074")
    stub = gateway_rpc.IndustrialGatewayServiceStub(channel)
    md = (
        (
            "authorization",
            f"Bearer {os.environ['WIND_HUB_DCE_TARGET_SINK_TOKEN']}",
        ),
    )
    reply = stub.ClaimTargets(
        gateway.ClaimTargetsRequest(
            gateway_id="dcems-target-01",
            owner_id="t05-pfr-mode",
            variable_ids=["primary_frequency_mode"],
            action="ACQUIRE",
            lease_ms=60000,
        ),
        metadata=md,
        timeout=5,
    )
    if not reply.accepted or not reply.lease_token:
        channel.close()
        raise AssertionError(f"cannot acquire PFR device-mode lease: {reply.error_code}")
    return channel, stub, reply.lease_token, md


def _acquire_mode_lease(
    stub: gateway_rpc.IndustrialGatewayServiceStub,
    md: tuple[tuple[str, str], ...],
) -> str:
    reply = stub.ClaimTargets(
        gateway.ClaimTargetsRequest(
            gateway_id="dcems-target-01",
            owner_id="t05-pfr-mode",
            variable_ids=["primary_frequency_mode"],
            action="ACQUIRE",
            lease_ms=60000,
        ),
        metadata=md,
        timeout=5,
    )
    if not reply.accepted or not reply.lease_token:
        raise AssertionError(f"cannot acquire PFR device-mode lease: {reply.error_code}")
    return reply.lease_token


def _update_mode(
    stub: gateway_rpc.IndustrialGatewayServiceStub,
    token: str,
    md: tuple[tuple[str, str], ...],
    enabled: bool,
) -> str:
    """Renew then write; re-acquire once if the prior lease was lost. Returns live token."""
    try:
        renewed = stub.ClaimTargets(
            gateway.ClaimTargetsRequest(
                gateway_id="dcems-target-01",
                owner_id="t05-pfr-mode",
                variable_ids=["primary_frequency_mode"],
                action="RENEW",
                lease_token=token,
                lease_ms=60000,
            ),
            metadata=md,
            timeout=5,
        )
        live = renewed.lease_token if renewed.accepted and renewed.lease_token else token
        if not renewed.accepted and renewed.error_code == "LEASE_LOST":
            live = _acquire_mode_lease(stub, md)
        elif not renewed.accepted:
            raise AssertionError(f"lease renew failed: {renewed.error_code}")
    except grpc.RpcError as exc:
        if exc.code() != grpc.StatusCode.FAILED_PRECONDITION:
            raise
        live = _acquire_mode_lease(stub, md)
    reply = stub.UpdateVariables(
        gateway.UpdateVariablesRequest(
            gateway_id="dcems-target-01",
            lease_token=live,
            values=[
                gateway.VariableUpdate(
                    variable_id="primary_frequency_mode",
                    value=encode_scalar(enabled),
                )
            ],
        ),
        metadata=md,
        timeout=5,
    )
    assert len(reply.results) == 1 and reply.results[0].success, reply
    return live


def _oem_mode() -> bool | None:
    project = os.environ.get("DCEMS_T05_COMPOSE_PROJECT", "")
    if not project.startswith("dcems-t05-pfr-"):
        raise ValueError("PFR test must use an isolated Compose project")
    import subprocess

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
            "SELECT ems_is_fre_mod FROM data.d_fp ORDER BY tm DESC LIMIT 1;",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    state = result.stdout.strip().lower()
    if not state:
        # OEM Value.dataChanged only persists ems_is_fre_mod after an actual
        # false→true or true→false transition. A cold start that never
        # activated PFR has no history value; treat that as not-ON (False).
        # Activation still requires an explicit 't' row.
        return False
    assert state in {"t", "f"}, state
    return state == "t"


def _wait_oem_mode(expected: bool, timeout_s: float = 45) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if _oem_mode() is expected:
            return
        time.sleep(1.0)
    raise AssertionError(f"OEM PFR mode did not become {expected}")


def _renew_mode_lease(
    stub: gateway_rpc.IndustrialGatewayServiceStub,
    token: str,
    md: tuple[tuple[str, str], ...],
) -> None:
    response = stub.ClaimTargets(
        gateway.ClaimTargetsRequest(
            gateway_id="dcems-target-01",
            owner_id="t05-pfr-mode",
            variable_ids=["primary_frequency_mode"],
            action="RENEW",
            lease_token=token,
            lease_ms=60000,
        ),
        metadata=md,
        timeout=5,
    )
    assert response.accepted and response.lease_token in ("", token), response


def _observe_dispatch(
    baseline: set[str],
    stub: gateway_rpc.IndustrialGatewayServiceStub,
    token: str,
    md: tuple[tuple[str, str], ...],
) -> tuple[dict[str, dict[str, Any]], str]:
    """Consume only new Commander event IDs after PFR activation. Returns (obs, live_token)."""
    observed: dict[str, dict[str, Any]] = {}
    seen = set(baseline)
    deadline = time.monotonic() + 160
    last_renewed = time.monotonic()
    while time.monotonic() < deadline:
        if time.monotonic() - last_renewed >= 5:
            token = _update_mode(stub, token, md, True)
            last_renewed = time.monotonic()
        for event in _events():
            if event.event_id in seen:
                continue
            seen.add(event.event_id)
            marker = "protocol write event "
            if marker not in event.message:
                continue
            request_id = event.message.split(marker, 1)[1].strip()
            outcome = _cli("commander", "request-result", request_id).get("data", {})
            if outcome.get("state") != "SUCCEEDED" or outcome.get("io_settled") is not True:
                continue
            for command in outcome.get("commands", []):
                command_id = str(command["command_id"])
                command_result = _cli("commander", "result", command_id).get("data", {})
                device = str(command_result.get("device_id", ""))
                if (
                    device not in EXPECTED
                    or command_result.get("point_id") != "active_power_setpoint"
                    or command_result.get("outcome") != "CONFIRMED_SUCCESS"
                    or not _execution_applied(command_id)
                ):
                    continue
                observed[device] = {
                    "command_id": command_id,
                    "request_id": request_id,
                    "dg_applied": True,
                }
        frames = {
            int(frame["listen_port"]) - 15321 + 1
            for frame in _frames()
            if frame["function"] == 16 and frame["address"] == 41557
        }
        if set(observed) == EXPECTED and frames == set(range(1, 11)):
            return observed, token
        time.sleep(2.0)
    return observed, token


def test_t05_c_pfr_ten_wtg_physical_closed_loop() -> None:
    path = Path(os.environ["DCEMS_T05_PFR_INPUT_PROOF"])
    validate_industrial_proof(path)
    seed = json.loads((BASE / "server" / "data.json").read_text(encoding="utf-8"))
    flags = {str(row["varPath"]): str(row["val"]).lower() for row in seed["emsConfig"]}
    assert flags["bFreCtrlEnableFlag"] == "true"
    assert flags["emsActPowerEnable"] == "false"
    assert flags["emsReactPowerEnable"] == "false"
    _wait_oem_mode(False)
    preexisting = {event.event_id for event in _events()}
    with ModbusTcpClient(host="127.0.0.1", port=PROFACE_PORT, timeout=5) as client:
        assert client.connect(), "OEM Proface target writer unavailable"
        reply = client.write_registers(TARGET_REGISTER, _words_cdab(PFR_TARGET_KW), device_id=1)
        assert not reply.isError(), reply
    assert _wait_for_factory_update(
        PFR_TARGET_KW
    ), "OEM FactoryPoints.emsFreDst was not updated through industrial input"
    channel, stub, lease, md = _mode_owner()
    commands: dict[str, dict[str, Any]] = {}
    power_kw: dict[str, float] = {}
    comparison_kw: dict[str, float] = {}
    try:
        lease = _update_mode(stub, lease, md, True)
        _wait_oem_mode(True)
        commands, lease = _observe_dispatch(preexisting, stub, lease, md)
        last_renewed = time.monotonic()
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            if time.monotonic() - last_renewed >= 5:
                lease = _update_mode(stub, lease, md, True)
                last_renewed = time.monotonic()
            power_kw = {f"WTG{i:02d}": _database_row(f"WTG{i:02d}")[0] for i in range(1, 11)}
            comparison_kw = {}
            for index in range(1, 11):
                device = f"WTG{index:02d}"
                sample = _gateway_read(
                    f"dcems-target-{index:02d}",
                    "127.0.0.1:52074",
                    ["sim_active_power"],
                    "WIND_HUB_DCE_TARGET_OPERATOR_TOKEN",
                )["sim_active_power"]
                assert sample.quality == "GOOD" and sample.freshness == "CURRENT"
                gateway_kw = float(_sample_scalar(sample)) / 1000.0
                comparison_kw[device] = abs(power_kw[device] - gateway_kw)
            if (
                abs(sum(power_kw.values()) - PFR_TARGET_KW) <= 150
                and max(comparison_kw.values()) <= 50
            ):
                break
            time.sleep(2.0)
    finally:
        try:
            lease = _update_mode(stub, lease, md, False)
            _wait_oem_mode(False)
        finally:
            try:
                stub.ClaimTargets(
                    gateway.ClaimTargetsRequest(
                        gateway_id="dcems-target-01",
                        owner_id="t05-pfr-mode",
                        variable_ids=["primary_frequency_mode"],
                        action="RELEASE",
                        lease_token=lease,
                    ),
                    metadata=md,
                    timeout=5,
                )
            except grpc.RpcError:
                pass
            finally:
                channel.close()
    frames = {
        int(frame["listen_port"]) - 15321 + 1
        for frame in _frames()
        if frame["function"] == 16 and frame["address"] == 41557
    }
    total = sum(power_kw.values())
    report = {
        "at": datetime.now(UTC).isoformat(),
        "mode": "pfr",
        "industrial_target_kw": PFR_TARGET_KW,
        "commands": commands,
        "fc16_devices": sorted(frames),
        "physical_wtg_kw": power_kw,
        "gateway_dcems_absolute_difference_kw": comparison_kw,
        "plant_power_kw": total,
        "mode_restored_to_false": True,
        "pfr_control_verified": set(commands) == EXPECTED
        and frames == set(range(1, 11))
        and abs(total - PFR_TARGET_KW) <= 150,
        "frequency_to_target_algorithm_verified": False,
    }
    _write_evidence("factory-pfr.json", report)
    assert set(commands) == EXPECTED, commands
    assert frames == set(range(1, 11)), frames
    assert set(comparison_kw) == EXPECTED
    assert max(comparison_kw.values()) <= 50, comparison_kw
    assert total == pytest.approx(PFR_TARGET_KW, abs=150.0)
