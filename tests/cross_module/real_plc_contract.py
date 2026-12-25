"""Verify the active Configuration view binds each INT source to a real G2 task."""

from __future__ import annotations

import os
import re
from typing import Any

import grpc

from contracts import acquisition_frame as frame
from contracts import configuration_pb2 as cfg
from contracts import configuration_pb2_grpc as cfg_rpc
from core.configuration.iec104_history import historical_point_readable
from core.configuration.semantic_identity import device_config_identity, point_table_identity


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


def collector_observation(manifest: dict[str, Any], segment: dict[str, Any]) -> dict[str, Any]:
    """Verify the claimed history subject has a live reliable Collector owner.

    A realtime IEC104 listener can serve Redis, but it cannot certify the
    synchronized GI -> JetStream -> Kafka -> TDengine history path.
    """
    roles = manifest["roles"]
    configuration = roles["configuration"]
    collector = roles["collector"]
    assert configuration["endpoint"].startswith(("127.0.0.1:", "localhost:"))
    assert configuration["token_env"].startswith("WIND_HUB_INT_")
    assert collector["service_id"]
    token = os.environ[configuration["token_env"]]
    assert len(token) >= 32
    with grpc.insecure_channel(configuration["endpoint"]) as channel:
        response = cfg_rpc.ConfigurationServiceStub(channel).GetServiceRuntimeConfig(
            cfg.GetServiceRuntimeConfigRequest(
                service_type=cfg.SERVICE_COLLECTOR,
                service_id=collector["service_id"],
            ),
            metadata=(("authorization", f"Bearer {token}"),),
            timeout=15,
        )
    assert (
        response.WhichOneof("config") == "collector"
    ), "BLOCKED: reliable Collector runtime config is unavailable"
    assert (
        response.config_hash == manifest["config_hash"]
    ), "BLOCKED: Collector does not use the signed Configuration version"
    dto = response.collector
    assert dto.service.service_id == collector["service_id"]
    delivery = [
        field.value.string_value
        for field in dto.service_parameters.fields
        if field.column == "delivery_mode" and field.value.WhichOneof("kind") == "string_value"
    ]
    ordered = any(t.model_id for t in dto.tasks)
    assert ordered or delivery == [
        "reliable"
    ], "BLOCKED: claimed history Collector is not configured for reliable delivery"
    device_id = segment["source_device_id"]
    devices = [device for device in dto.devices if device.device_id == device_id and device.enabled]
    assert (
        len(devices) == 1
    ), "BLOCKED: source device is absent from the signed reliable Collector view"
    device = devices[0]
    assert (
        device.protocol == segment["protocol"]
    ), "BLOCKED: Collector source device protocol differs from the real G2 protocol"
    assert any(
        task.collector_id == collector["service_id"]
        and task.device_group == device.group
        and task.effective_enabled
        and task.point_group in ("all", "")
        for task in dto.tasks
    ), "BLOCKED: no enabled complete-point reliable acquisition task for device"
    if ordered:
        owners = [
            t
            for t in dto.tasks
            if t.collector_id == collector["service_id"]
            and t.effective_enabled
            and t.requires_ack
            and t.model_id == device.model_id
            and t.device_group == device.group
            and t.point_group == "all"
        ]
        assert len(owners) == 1, "BLOCKED: expected one acknowledged acquisition task"
        expected = frame.subject(dto.farm.farm_id, collector["service_id"], owners[0].id, device_id)
        assert expected == segment["nats"]["subject"], "BLOCKED: task subject mismatch"
        (table,) = (t for t in dto.point_tables if t.table_name == device.point_table_name)
        names = tuple(
            sorted(
                (
                    p.point_name
                    for p in table.points
                    if historical_point_readable(table.protocol, p)
                ),
                key=str.encode,
            )
        )
        layout = frame.Layout(
            device.device_type,
            device_config_identity(device, table),
            point_table_identity(table),
            names,
        )
        return {**segment["nats"], "layout": layout}
    expected_subject = f"wh.hist.batch.{dto.farm.farm_id}.{collector['service_id']}.{device_id}"
    assert (
        segment["nats"]["subject"] == expected_subject
    ), "BLOCKED: manifest history subject is not owned by the reliable Collector"
    return {**segment["nats"], "layout": None}


def verify_reliable_collector(manifest: dict[str, Any], segment: dict[str, Any]) -> str:
    collector_observation(manifest, segment)
    return str(manifest["config_hash"])
