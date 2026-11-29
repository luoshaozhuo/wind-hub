"""Initialize T05 PFR industrial mode to OFF before OEM Server startup.

Only operates on the dedicated T05 loopback Gateway, through an authenticated
lease. Never modifies the vendor seed, JAR or a production industrial device.
"""

from __future__ import annotations

import contextlib
import os

import grpc

from contracts import industrial_gateway_pb2 as gw
from contracts import industrial_gateway_pb2_grpc as gw_rpc
from contracts.scalar_codec import encode_scalar

GATEWAY_ID = "dcems-target-01"
VARIABLE = "primary_frequency_mode"
OWNER = "t05-pfr-safe-init"


def disable_pfr_mode() -> None:
    """Set the industrial mode bit false using the official Gateway RPC."""
    if (
        os.environ.get("DCEMS_T05_MODE") != "pfr"
        or os.environ.get("DCEMS_T05_PFR_PROFACE_PILOT") != "1"
        or os.environ.get("DCEMS_ALLOW_LOCAL_SMOKE") != "1"
    ):
        raise ValueError("PFR safe init requires explicit isolated-mode opt-in")
    project = os.environ.get("DCEMS_T05_COMPOSE_PROJECT", "")
    if not project.startswith("dcems-t05-pfr-"):
        raise ValueError("unsafe T05 Compose project")
    token = os.environ["WIND_HUB_DCE_TARGET_SINK_TOKEN"]
    metadata = (("authorization", f"Bearer {token}"),)
    channel = grpc.insecure_channel("127.0.0.1:52074")
    stub = gw_rpc.IndustrialGatewayServiceStub(channel)
    lease = ""
    try:
        reply = stub.ClaimTargets(
            gw.ClaimTargetsRequest(
                gateway_id=GATEWAY_ID,
                owner_id=OWNER,
                variable_ids=[VARIABLE],
                action="ACQUIRE",
                lease_ms=15000,
            ),
            metadata=metadata,
            timeout=5,
        )
        if not reply.accepted or not reply.lease_token:
            raise RuntimeError("PFR safe-init mode lease denied")
        lease = reply.lease_token
        result = stub.UpdateVariables(
            gw.UpdateVariablesRequest(
                gateway_id=GATEWAY_ID,
                lease_token=lease,
                values=[
                    gw.VariableUpdate(
                        variable_id=VARIABLE,
                        value=encode_scalar(False),
                    )
                ],
            ),
            metadata=metadata,
            timeout=5,
        )
        if len(result.results) != 1 or not result.results[0].success:
            raise RuntimeError("PFR safe-init mode update was rejected")
    finally:
        if lease:
            with contextlib.suppress(grpc.RpcError):
                stub.ClaimTargets(
                    gw.ClaimTargetsRequest(
                        gateway_id=GATEWAY_ID,
                        owner_id=OWNER,
                        variable_ids=[VARIABLE],
                        action="RELEASE",
                        lease_token=lease,
                    ),
                    metadata=metadata,
                    timeout=5,
                )
        channel.close()
    print("T05 PFR industrial mode initialized OFF")


if __name__ == "__main__":
    disable_pfr_mode()
