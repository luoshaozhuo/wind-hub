"""Verify the active Configuration view binds each INT source to a real G2 task."""

from __future__ import annotations

import os
import re
from typing import Any

import grpc

from contracts import configuration_pb2 as cfg
from contracts import configuration_pb2_grpc as cfg_rpc


def verify_plc_protocol(manifest: dict[str, Any], segment: dict[str, Any]) -> str:
    """Fail closed unless the configured G2 maps the claimed actual PLC protocol.

    This checks the authoritative, active Configuration DTO, not a string
    supplied by the test manifest or a synthetic in-memory adapter.
    """
    roles = manifest["roles"]
    configuration = roles["configuration"]
    g2 = segment["gateway_g2"]
    service = roles["gateway_g2"]
    endpoint = configuration["endpoint"]
    assert endpoint.startswith(("127.0.0.1:", "localhost:"))
    token_env = configuration["token_env"]
    assert token_env.startswith("WIND_HUB_INT_")
    token = os.environ[token_env]
    assert len(token) >= 32
    with grpc.insecure_channel(endpoint) as channel:
        response = cfg_rpc.ConfigurationServiceStub(channel).GetServiceRuntimeConfig(
            cfg.GetServiceRuntimeConfigRequest(
                service_type=cfg.SERVICE_GATEWAY,
                service_id=service["service_id"],
            ),
            metadata=(("authorization", f"Bearer {token}"),),
            timeout=15,
        )
    assert response.WhichOneof("config") == "gateway"
    assert re.fullmatch(r"[0-9a-f]{64}", response.config_hash)
    assert response.config_hash == manifest["config_hash"]
    devices = [
        device
        for device in response.gateway.devices
        if device.device_id == g2["device_id"] and device.enabled
    ]
    assert len(devices) == 1, "BLOCKED: no enabled G2 PLC device in active Configuration"
    assert devices[0].protocol.lower() == segment["protocol"], (
        f"BLOCKED: G2 protocol {devices[0].protocol} does not match "
        f"claimed PLC source {segment['protocol']}"
    )
    assert any(
        task.effective_enabled
        and task.device_id == g2["device_id"]
        and task.gateway_id == g2["gateway_id"]
        for task in response.gateway.tasks
    ), "BLOCKED: G2 has no enabled task for the selected PLC protocol"
    return response.config_hash
