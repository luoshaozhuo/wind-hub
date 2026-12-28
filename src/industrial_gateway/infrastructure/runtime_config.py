"""Resolve typed Gateway RuntimeConfig without YAML, snapshots, or implicit defaults.

The Industrial Gateway supports Modbus TCP, IEC104 and ADS Server listeners.
Unsupported protocol roles fail closed rather than pretending to expose
an unimplemented Client adapter.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast

from contracts import configuration_pb2 as config_pb
from contracts.scalar_codec import decode_scalar
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import (
    RegisterMap,
    RegisterMapping,
)
from industrial_gateway.infrastructure.config.resolution import (
    ResolvedGateway,
    ResolvedServer,
    ResolvedVariable,
)
from industrial_gateway.infrastructure.config.schema import (
    GrpcConfig,
    MetricsConfig,
    SecurityCaller,
    SecurityConfig,
    ServerConfig,
)

_ADS_SCALAR_TYPES = {
    "BOOL": "bool",
    "SINT": "int8",
    "USINT": "uint8",
    "INT": "int16",
    "UINT": "uint16",
    "DINT": "int32",
    "UDINT": "uint32",
    "LINT": "int64",
    "ULINT": "uint64",
    "REAL": "float32",
    "LREAL": "float64",
}
_ADS_CANONICAL_TYPES = frozenset(_ADS_SCALAR_TYPES.values())


def _gateway_scalar_type(protocol: str, data_type: str) -> str:
    """Resolve ADS schema's native scalar names to Gateway store/codec types."""
    if protocol != "ads":
        return data_type
    if data_type in _ADS_CANONICAL_TYPES:
        return data_type
    normalized = _ADS_SCALAR_TYPES.get(data_type.upper())
    if normalized is None:
        raise ValueError(f"Gateway ADS scalar type is unsupported: {data_type}")
    return normalized


def _fields(fields: object) -> dict[str, Any]:
    return {
        field.column: decode_scalar(field.value)
        for field in fields  # type: ignore[attr-defined]
    }


def _control(task: config_pb.RuntimeGatewayTask) -> dict[str, Any]:
    parameters = _fields(task.control_parameters)
    raw = parameters.get("control")
    if not isinstance(raw, str):
        raise ValueError(f"Gateway Task {task.id} requires a JSON control object")
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError(f"Gateway Task {task.id} control is not a JSON object")
    return parsed


def build_gateway_runtime(
    source: CurrentRuntimeConfig,
) -> ResolvedGateway:
    """Build one immutable Gateway listener plan from the Configuration response.

    No fallback configuration and no side effects are allowed at this stage.
    """
    response = source.config
    if response.WhichOneof("config") != "gateway":
        raise ValueError("Gateway runtime DTO expected")
    config = response.gateway
    if config.service.service_id != response.service_id:
        raise ValueError("Gateway service identity mismatch")
    if config.service.farm_id != config.farm.farm_id:
        raise ValueError("Gateway Farm mismatch")

    parameters = _fields(config.service_parameters.fields)
    grpc_config = GrpcConfig(
        listen_host=config.service.bind_host,
        listen_port=config.service.port,
        sink_listener_port=None,
        max_active_rpcs=int(parameters.get("max_active_rpcs", 64)),
        request_max_bytes=int(parameters.get("max_request_bytes", 2097152)),
    )
    metrics = MetricsConfig(
        window_seconds=int(parameters.get("metrics_window_seconds", 60)),
        collect_interval_ms=int(parameters.get("metrics_collect_interval_ms", 1000)),
    )
    # This internal shape is sufficient for the existing Gateway Application.
    # It deliberately does not manufacture legacy security-token YAML.
    security = SecurityConfig(
        callers=(
            SecurityCaller(
                caller_id="cli",
                token_env="WIND_HUB_GATEWAY_CLI_TOKEN",
                permissions=("read", "lifecycle", "diagnose"),
            ),
            SecurityCaller(
                caller_id="sink",
                token_env="WIND_HUB_GATEWAY_SINK_TOKEN",
                permissions=("read", "inject"),
            ),
            SecurityCaller(
                caller_id="generator",
                token_env="WIND_HUB_GATEWAY_GENERATOR_TOKEN",
                permissions=("read", "inject"),
            ),
        )
    )
    service = SimpleNamespace(
        service_id=response.service_id,
        grpc=grpc_config,
        metrics=metrics,
        security=security,
    )
    devices = {device.device_id: device for device in config.devices}
    tables = {table.table_name: table for table in config.point_tables}
    if len(devices) != len(config.devices) or len(tables) != len(config.point_tables):
        raise ValueError("duplicate Gateway device or point table")
    servers: dict[str, ResolvedServer] = {}
    listeners: set[tuple[str, int]] = set()
    for task in config.tasks:
        if task.id in servers:
            raise ValueError("duplicate Gateway Task ID")
        if task.gateway_id != response.service_id:
            raise ValueError("Gateway Task belongs to another Service")
        device = devices.get(task.device_id)
        if device is None or device.farm_id != config.farm.farm_id:
            raise ValueError("Gateway Task device not in its Farm")
        table = tables.get(device.point_table_name)
        if table is None or table.protocol != device.protocol:
            raise ValueError("Gateway Device model PointTable mismatch")
        active = bool(
            task.effective_enabled
            and device.enabled
            and config.service.enabled
            and config.farm.enabled
        )
        if active and device.protocol not in {"modbus", "iec104", "ads"}:
            raise ValueError(
                f"Gateway Task {task.id} enables unimplemented " f"{device.protocol} Server"
            )
        endpoint = (task.listen_host, task.listen_port)
        if active and endpoint in listeners:
            raise ValueError("duplicate active Gateway listen endpoint")
        listeners.add(endpoint)
        controls = _control(task)
        server = ServerConfig.model_validate(
            {
                "server_id": task.id,
                "device_id": task.device_id,
                "listen_host": task.listen_host,
                "listen_port": task.listen_port,
                "desired_state": "START" if active else "STOP",
                "read_stale_after_ms": controls.pop("read_stale_after_ms", None),
                "control": controls,
            }
        )
        opts = _fields(device.protocol_parameters)
        word_order = opts.get("word_order") or "big_endian"
        slave_id = opts.get("slave_id")
        variables: dict[str, ResolvedVariable] = {}
        registers: list[RegisterMapping] = []
        for point in table.points:
            if point.point_name in variables:
                raise ValueError("Gateway point identity is ambiguous")
            address = _fields(point.protocol_address_fields)
            variables[point.point_name] = ResolvedVariable(
                variable_id=point.point_name,
                data_type=_gateway_scalar_type(device.protocol, point.raw_dtype),
                scale=point.scale * point.raw_scale_to_base / point.business_scale_to_base
                if point.business_scale_to_base
                else 1.0,
                offset=(
                    point.offset * point.raw_scale_to_base
                    + point.raw_offset_to_base
                    - point.business_offset_to_base
                )
                / point.business_scale_to_base
                if point.business_scale_to_base
                else 0.0,
                address=address,
            )
            if device.protocol == "modbus":
                mapping = RegisterMapping(
                    device_id=device.device_id,
                    point_id=point.point_name,
                    area=cast(Any, address["register_type"]),
                    address=int(address["address"]),
                    data_type=point.raw_dtype,
                    word_order=cast(Any, word_order),
                )
                if mapping.count != address.get("count"):
                    raise ValueError("Modbus register span does not match data type")
                if slave_id is not None and address.get("slave_id") != slave_id:
                    raise ValueError("Modbus Point Unit ID differs from Device Unit ID")
                registers.append(mapping)
        if device.protocol == "modbus":
            if type(slave_id) is not int or not 1 <= slave_id <= 247:
                raise ValueError("Modbus Gateway Server requires valid Slave ID")
            RegisterMap(registers)
        for control_mapping in server.control.mappings:
            variable = variables.get(control_mapping.variable_id)
            if variable is None:
                raise ValueError("Gateway control mapping refers to missing point")
            if device.protocol == "modbus" and variable.address.get("register_type") not in {
                "coil",
                "holding",
            }:
                raise ValueError("Gateway control target is not writable")
        servers[task.id] = ResolvedServer(
            settings=server,
            protocol=device.protocol,
            variables=variables,
            registers=tuple(registers),
            unit_id=slave_id if device.protocol == "modbus" else None,
            ams_net_id=opts.get("target_net_id") if device.protocol == "ads" else None,
            ams_port=device.port if device.protocol == "ads" else None,
        )
    if not any(v.settings.control.simulation is not None for v in servers.values()):
        service.security = SecurityConfig(
            callers=tuple(c for c in security.callers if c.caller_id != "generator")
        )
    return ResolvedGateway(
        service=service,
        servers=servers,
        revision=source.config_hash,
    )
