"""T05-only station measurement publisher using official Gateway lease RPCs.

This test fixture sums ten current measured WTGs. DCEMS still consumes the
result via its original Modbus station reader; the fixture never sends controls.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import signal
import time
from datetime import UTC, datetime
from pathlib import Path
from threading import Event

import grpc

from contracts import industrial_gateway_pb2 as gw
from contracts import industrial_gateway_pb2_grpc as gw_rpc
from contracts.scalar_codec import decode_scalar, encode_scalar

GATEWAY_ID = "dcems-target-01"
POINTS = ("sim_plant_active_power", "sim_plant_reactive_power")
OWNER = "t05-station-measurements"
LEASE_MS = 10000


def sum_current_turbines(
    reader: gw_rpc.IndustrialGatewayServiceStub,
    metadata: tuple[tuple[str, str], ...],
) -> tuple[float, float]:
    """Never publish fabricated station totals when any WTG is stale."""
    active = 0.0
    reactive = 0.0
    for index in range(1, 11):
        response = reader.ReadVariables(
            gw.ReadVariablesRequest(
                gateway_id=f"dcems-target-{index:02d}",
                variable_ids=["sim_active_power", "sim_reactive_power"],
            ),
            metadata=metadata,
            timeout=5,
        )
        values = {item.point_id: item for item in response.values}
        for name in ("sim_active_power", "sim_reactive_power"):
            sample = values.get(name)
            if sample is None or sample.quality != "GOOD" or sample.freshness != "CURRENT":
                raise RuntimeError(f"station input unavailable WTG{index:02d}:{name}")
        active += float(decode_scalar(values["sim_active_power"].value))
        reactive += float(decode_scalar(values["sim_reactive_power"].value))
    return active, reactive


def _write_state(path: Path, *, active: float, reactive: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "at": datetime.now(UTC).isoformat(),
                "source_devices": 10,
                "sim_plant_active_power_w": active,
                "sim_plant_reactive_power_var": reactive,
                "published_via_gateway_lease": True,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def run(state_path: Path, interval_s: float) -> None:
    """Own only two station feedback variables; fail closed on lease errors."""
    if interval_s <= 0:
        raise ValueError("interval_s must be positive")
    reader_token = os.environ["WIND_HUB_DCE_TARGET_OPERATOR_TOKEN"]
    writer_token = os.environ["WIND_HUB_DCE_TARGET_SINK_TOKEN"]
    read_md = (("authorization", f"Bearer {reader_token}"),)
    write_md = (("authorization", f"Bearer {writer_token}"),)
    stop = Event()
    signal.signal(signal.SIGTERM, lambda _signal, _frame: stop.set())
    signal.signal(signal.SIGINT, lambda _signal, _frame: stop.set())
    read_channel = grpc.insecure_channel("127.0.0.1:52074")
    write_channel = grpc.insecure_channel("127.0.0.1:52075")
    reader = gw_rpc.IndustrialGatewayServiceStub(read_channel)
    writer = gw_rpc.IndustrialGatewayServiceStub(write_channel)
    lease = ""
    last_renew = time.monotonic()
    try:
        response = writer.ClaimTargets(
            gw.ClaimTargetsRequest(
                gateway_id=GATEWAY_ID,
                owner_id=OWNER,
                variable_ids=list(POINTS),
                action="ACQUIRE",
                lease_ms=LEASE_MS,
            ),
            metadata=write_md,
            timeout=5,
        )
        if not response.accepted or not response.lease_token:
            raise RuntimeError("T05 station lease denied")
        lease = response.lease_token
        while not stop.is_set():
            if time.monotonic() - last_renew >= 3:
                renewed = writer.ClaimTargets(
                    gw.ClaimTargetsRequest(
                        gateway_id=GATEWAY_ID,
                        owner_id=OWNER,
                        variable_ids=list(POINTS),
                        action="RENEW",
                        lease_token=lease,
                        lease_ms=LEASE_MS,
                    ),
                    metadata=write_md,
                    timeout=5,
                )
                if not renewed.accepted or renewed.lease_token not in ("", lease):
                    raise RuntimeError("T05 station lease renewal failed")
                last_renew = time.monotonic()
            try:
                active, reactive = sum_current_turbines(reader, read_md)
            except RuntimeError as exc:
                print(f"station measurement temporarily unavailable: {exc}", flush=True)
                stop.wait(interval_s)
                continue
            result = writer.UpdateVariables(
                gw.UpdateVariablesRequest(
                    gateway_id=GATEWAY_ID,
                    lease_token=lease,
                    values=[
                        gw.VariableUpdate(variable_id=POINTS[0], value=encode_scalar(active)),
                        gw.VariableUpdate(variable_id=POINTS[1], value=encode_scalar(reactive)),
                    ],
                ),
                metadata=write_md,
                timeout=5,
            )
            if {entry.variable_id for entry in result.results} != set(POINTS):
                raise RuntimeError("incomplete station measurement update")
            if not all(entry.success for entry in result.results):
                raise RuntimeError("station measurement update rejected")
            _write_state(state_path, active=active, reactive=reactive)
            stop.wait(interval_s)
    finally:
        if lease:
            with contextlib.suppress(grpc.RpcError):
                writer.ClaimTargets(
                    gw.ClaimTargetsRequest(
                        gateway_id=GATEWAY_ID,
                        owner_id=OWNER,
                        variable_ids=list(POINTS),
                        action="RELEASE",
                        lease_token=lease,
                    ),
                    metadata=write_md,
                    timeout=5,
                )
        read_channel.close()
        write_channel.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="T05 plant station measurement fixture")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--interval-seconds", type=float, default=1.0)
    args = parser.parse_args()
    run(args.state, args.interval_seconds)


if __name__ == "__main__":
    main()
