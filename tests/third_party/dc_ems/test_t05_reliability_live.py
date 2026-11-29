"""T05 final reliability: real ten-WTG isolation and recovery, opt-in only.

The tests operate on an already running *isolated* T05 FACTORY environment.
Every fault injection has a finally restore path; no vendor code is modified.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import time
from datetime import datetime
from typing import Any, cast

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import industrial_gateway_pb2_grpc as gateway_rpc
from tests.third_party.dc_ems.test_t04_unified_live import _gateway_read
from tests.third_party.dc_ems.test_t05_factory_control_live import (
    BASE,
    _cli,
    _database_row,
)

pytestmark = pytest.mark.skipif(
    os.environ.get("DCEMS_T05_LIVE") != "1"
    or os.environ.get("DCEMS_T05_ALLOW_CONTROL") != "1"
    or os.environ.get("DCEMS_ALLOW_LOCAL_SMOKE") != "1"
    or os.environ.get("DCEMS_T05_MODE") != "agc",
    reason="NOT_RUN: isolated T05 control runtime and explicit opt-in required",
)

TARGET_GRPC = "127.0.0.1:52074"
OPERATOR = "WIND_HUB_DCE_TARGET_OPERATOR_TOKEN"
STOPPED_DEVICE = "WTG02"
STOPPED_GATEWAY = "dcems-target-02"


def _sample(device: int, point: str) -> Any:
    return _gateway_read(
        f"dcems-target-{device:02d}",
        TARGET_GRPC,
        [point],
        OPERATOR,
    )[point]


def _wait_sample(device: int, point: str, freshness: str, timeout_s: float = 45) -> Any:
    deadline = time.monotonic() + timeout_s
    last: Any = None
    while time.monotonic() < deadline:
        last = _sample(device, point)
        if last.freshness == freshness:
            return last
        time.sleep(0.5)
    raise AssertionError(f"WTG{device:02d}:{point} freshness not {freshness}: {last}")


def _delivery_state(delivery_id: str) -> str:
    response = _cli("sink", "deliveries")
    items = cast(list[dict[str, Any]], response.get("data", {}).get("deliveries") or [])
    for item in items:
        if item.get("delivery_id") == delivery_id:
            return str(item.get("actual_state"))
    raise AssertionError(f"missing delivery {delivery_id}")


def _wait_delivery(delivery_id: str, state: str, timeout_s: float = 45) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if _delivery_state(delivery_id) == state:
            return
        time.sleep(0.5)
    raise AssertionError(f"{delivery_id} never became {state}")


def _station_state() -> dict[str, Any]:
    file = BASE / "state" / "t05-station-ready.json"
    return cast(dict[str, Any], json.loads(file.read_text(encoding="utf-8")))


def _dcems_com(device: int) -> str:
    """Read the OEM communication state from the isolated database."""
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
            f"SELECT ems_com_state FROM data.d_wtg{device:02d} ORDER BY tm DESC LIMIT 1;",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _wait_dcems_com(device: int, expected: str, timeout_s: float = 50) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if _dcems_com(device) == expected:
            return
        time.sleep(1.0)
    raise AssertionError(f"OEM WTG{device:02d} com state did not become {expected}")


def _record(name: str, data: dict[str, Any]) -> None:
    directory = BASE / "state" / "t05-reliability-evidence"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _check_other_nine(point: str = "sim_active_power") -> None:
    for index in range(1, 11):
        if index == 2:
            continue
        sample = _sample(index, point)
        assert sample.quality == "GOOD" and sample.freshness == "CURRENT", (
            index,
            sample,
        )


def test_t05_d_single_delivery_stale_station_and_recovery() -> None:
    """A stale input cannot be passed off as a fresh plant total."""
    assert _sample(2, "sim_active_power").freshness == "CURRENT"
    delivery = "dcems_wtg02"
    try:
        _cli("sink", "stop", delivery, "--yes")
        _wait_delivery(delivery, "STOPPED")
        stale = _wait_sample(2, "sim_active_power", "STALE", timeout_s=45)
        assert stale.quality == "BAD" and stale.error_code == "STALE_VALUE"
        _check_other_nine()
        # One stale turbine blocks aggregation. Its last published value may
        # persist in Modbus, so verify lack of new station publication.
        time.sleep(2.0)
        frozen = _station_state()
        started = time.monotonic()
        reference = frozen["at"]
        time.sleep(3.0)
        assert (
            _station_state()["at"] == reference
        ), "station publisher continued despite stale WTG02"
        station_stale = _wait_sample(1, "sim_plant_active_power", "STALE", 20)
        assert station_stale.quality == "BAD", station_stale
        _record(
            "single-delivery-stale.json",
            {
                "device": STOPPED_DEVICE,
                "gateway_freshness": stale.freshness,
                "gateway_quality": stale.quality,
                "other_nine_current": True,
                "station_publication_stopped": True,
                "station_gateway_freshness": station_stale.freshness,
                "observed_for_s": time.monotonic() - started,
                "dcems_modbus_quality_supported": False,
            },
        )
    finally:
        _cli("sink", "start", delivery, "--yes")
        _wait_delivery(delivery, "RUNNING")
    restored = _wait_sample(2, "sim_active_power", "CURRENT")
    assert restored.quality == "GOOD"
    start_at = datetime.fromisoformat(reference)
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if datetime.fromisoformat(_station_state()["at"]) > start_at:
            break
        time.sleep(0.5)
    else:
        raise AssertionError("station totals failed to resume after WTG02 recovery")


def test_t05_d_gateway_disconnect_isolated_and_restored() -> None:
    """WTG02 Modbus listener fails while other nine gateways remain live."""
    _wait_dcems_com(2, "t")
    token = os.environ[OPERATOR]
    channel = grpc.insecure_channel(TARGET_GRPC)
    stub = gateway_rpc.IndustrialGatewayServiceStub(channel)
    md = (("authorization", f"Bearer {token}"),)
    stopped = False
    try:
        before = stub.GetGateway(common.ObjectId(id=STOPPED_GATEWAY), metadata=md, timeout=10)
        stop = stub.StopGateway(
            common.OperationRequest(id=STOPPED_GATEWAY, expected_revision=before.gateway.revision),
            metadata=md,
            timeout=10,
        )
        assert stop.accepted, stop
        stopped = True
        time.sleep(2.0)
        with pytest.raises(OSError):
            socket.create_connection(("127.0.0.1", 15122), timeout=1).close()
        _check_other_nine()
        _wait_dcems_com(2, "f")
        _record(
            "single-gateway-disconnect.json",
            {
                "device": STOPPED_DEVICE,
                "modbus_listener_refused_connection": True,
                "other_nine_good_current": True,
                "dcems_com_during_outage": "f",
                "dcems_control_during_outage": "NOT_VERIFIED",
            },
        )
    finally:
        if stopped:
            revision = stub.GetGateway(
                common.ObjectId(id=STOPPED_GATEWAY), metadata=md, timeout=10
            ).gateway.revision
            restored = stub.StartGateway(
                common.OperationRequest(id=STOPPED_GATEWAY, expected_revision=revision),
                metadata=md,
                timeout=10,
            )
            assert restored.accepted, restored
        channel.close()
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", 15122), timeout=1):
                break
        except OSError:
            time.sleep(0.5)
    else:
        pytest.fail("WTG02 listener did not recover after StartGateway")
    assert _wait_sample(2, "sim_active_power", "CURRENT").quality == "GOOD"
    _database_row(STOPPED_DEVICE)
    _wait_dcems_com(2, "t")
