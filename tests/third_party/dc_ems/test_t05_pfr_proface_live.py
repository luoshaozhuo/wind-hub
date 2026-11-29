"""Live proof that the released OEM Modbus Proface slave updates fp.emsFreDst.

This test does not enable PFR. It requires a separately bootstrapped test DB,
a registered OEM Proface metadata row, and a loopback-only Docker port.
An FC16 ACK alone is insufficient: actual factory history must change.
"""

from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import time
from datetime import UTC, datetime

import pytest
from pymodbus.client import ModbusTcpClient

from tests.third_party.dc_ems.t05_pfr_proface_candidate import (
    PROFACE_PORT,
    TARGET_REGISTER,
)
from tests.third_party.dc_ems.test_t05_factory_control_live import BASE

pytestmark = pytest.mark.skipif(
    os.environ.get("DCEMS_T05_PFR_PROFACE_PILOT") != "1"
    or os.environ.get("DCEMS_T05_LIVE") != "1"
    or os.environ.get("DCEMS_ALLOW_LOCAL_SMOKE") != "1"
    or os.environ.get("DCEMS_T05_MODE") != "agc",
    reason="NOT_RUN: requires isolated read/write Proface candidate with PFR disabled",
)


def _words_cdab(value: float) -> list[int]:
    """Encode float32 into two Modbus registers with the OEM CDAB order."""
    if not math.isfinite(value) or not 0 <= value <= 10000:
        raise ValueError("invalid test-only active power target")
    first, second = struct.unpack(">HH", struct.pack(">f", value))
    return [second, first]


def _oem_target_kw() -> float | None:
    project = os.environ.get("DCEMS_T05_COMPOSE_PROJECT", "")
    if not project.startswith("dcems-t05-pfr-"):
        raise ValueError("unsafe Compose project for Proface pilot")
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
            "SELECT ems_fre_dst FROM data.d_fp ORDER BY tm DESC LIMIT 1;",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    value = result.stdout.strip()
    if not value:
        return None
    return float(value)


def _wait_for_factory_update(value: float, timeout_s: float = 35.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        current = _oem_target_kw()
        if current is not None and current == pytest.approx(value, abs=0.1):
            return True
        time.sleep(0.5)
    return False


def test_released_oem_proface_fc16_updates_factory_pfr_target() -> None:
    """Require two actual FC16->FactoryPoints transitions, not register ACK."""
    seed = json.loads((BASE / "server" / "data.json").read_text(encoding="utf-8"))
    flags = {str(row["varPath"]): str(row["val"]).lower() for row in seed["emsConfig"]}
    assert (
        flags["bFreCtrlEnableFlag"] == "false"
    ), "PFR must be disabled while establishing target-input proof"
    values = (531.25, 623.5)
    before = _oem_target_kw()
    client = ModbusTcpClient(host="127.0.0.1", port=PROFACE_PORT, timeout=5)
    assert client.connect(), "OEM Proface Modbus slave did not listen on loopback"
    proof: list[dict[str, float | bool]] = []
    try:
        for expected in values:
            result = client.write_registers(TARGET_REGISTER, _words_cdab(expected), device_id=1)
            assert not result.isError(), f"OEM FC16 rejected: {result}"
            observed = _wait_for_factory_update(expected)
            proof.append({"sent_kw": expected, "oem_factory_changed": observed})
            assert observed, (
                "OEM Proface FC16 ACK did not propagate to FactoryPoints.emsFreDst; "
                "PFR target input must remain BLOCKED"
            )
    finally:
        client.close()
    directory = BASE / "state" / "t05-pfr-proface-evidence"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "industrial-target-proof.json").write_text(
        json.dumps(
            {
                "at": datetime.now(UTC).isoformat(),
                "before_kw": before,
                "fc16_register": TARGET_REGISTER,
                "proof": proof,
                "pfr_control_enabled": False,
                "verified_industrial_target_input": True,
                "pfr_e2e_verified": False,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
