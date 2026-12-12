"""Typed current-configuration retrieval for wind-hub business processes.

Configuration is authoritative; no local file fallback, revision polling,
or configuration notification subscription is permitted.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass

import grpc

from contracts import configuration_pb2 as config_pb
from contracts import configuration_pb2_grpc as config_rpc
from core.application.runtime_config_model import ConfigSource

_HASH_PATTERN = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, slots=True)
class RuntimeBootstrap:
    service_id: str
    configuration_endpoint: str

    @classmethod
    def from_environment(cls) -> RuntimeBootstrap:
        service_id = os.environ.get("SERVICE_ID", "")
        endpoint = os.environ.get("CONFIGURATION_ENDPOINT", "")
        if not service_id or service_id.strip() != service_id:
            raise ValueError("SERVICE_ID must be a nonempty service identity")
        if not endpoint or endpoint.strip() != endpoint:
            raise ValueError("CONFIGURATION_ENDPOINT must be a nonempty gRPC address")
        host, separator, port = endpoint.partition(":")
        if (
            host != "configuration"
            or separator != ":"
            or not port.isascii()
            or not port.isdecimal()
            or not 1 <= int(port) <= 65535
        ):
            raise ValueError("CONFIGURATION_ENDPOINT must be configuration:<port>")
        return cls(service_id=service_id, configuration_endpoint=endpoint)


CurrentRuntimeConfig = ConfigSource[config_pb.ServiceRuntimeConfigResponse]


async def get_runtime_config(
    bootstrap: RuntimeBootstrap,
    service_type: config_pb.ServiceType.ValueType,
    *,
    timeout: float = 10.0,
) -> CurrentRuntimeConfig:
    """Fetch exactly one typed, internally consistent Configuration response."""
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, int | float)
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise ValueError("configuration timeout must be positive and finite")
    if service_type not in (
        config_pb.SERVICE_COLLECTOR,
        config_pb.SERVICE_SINK,
        config_pb.SERVICE_STORAGE,
        config_pb.SERVICE_COMMANDER,
        config_pb.SERVICE_GATEWAY,
        config_pb.SERVICE_DATA_GENERATOR,
        config_pb.SERVICE_ENERGY_MANAGER,
    ):
        raise ValueError("unsupported business service type")
    async with grpc.aio.insecure_channel(
        bootstrap.configuration_endpoint,
        options=[
            ("grpc.max_receive_message_length", 64 * 1024 * 1024),
            ("grpc.max_send_message_length", 64 * 1024 * 1024),
        ],
    ) as channel:
        stub = config_rpc.ConfigurationServiceStub(channel)
        response = await stub.GetServiceRuntimeConfig(
            config_pb.GetServiceRuntimeConfigRequest(
                service_type=service_type,
                service_id=bootstrap.service_id,
            ),
            timeout=timeout,
        )
    expected_field = {
        config_pb.SERVICE_COLLECTOR: "collector",
        config_pb.SERVICE_SINK: "sink",
        config_pb.SERVICE_STORAGE: "storage",
        config_pb.SERVICE_COMMANDER: "commander",
        config_pb.SERVICE_GATEWAY: "gateway",
        config_pb.SERVICE_DATA_GENERATOR: "data_generator",
        config_pb.SERVICE_ENERGY_MANAGER: "energy_manager",
    }[service_type]
    if response.service_id != bootstrap.service_id or response.service_type != service_type:
        raise ValueError("Configuration returned mismatched service identity or type")
    if response.WhichOneof("config") != expected_field:
        raise ValueError("Configuration returned an incorrect runtime DTO")
    if _HASH_PATTERN.fullmatch(response.config_hash) is None:
        raise ValueError("Configuration returned an invalid service configuration hash")
    runtime = getattr(response, expected_field)
    if not runtime.HasField("service"):
        raise ValueError("Configuration returned a runtime DTO without service parameters")
    if service_type == config_pb.SERVICE_ENERGY_MANAGER:
        if runtime.service_id != bootstrap.service_id:
            raise ValueError("Configuration returned inconsistent EnergyManager identity")
    elif runtime.service.service_id != bootstrap.service_id:
        raise ValueError("Configuration returned inconsistent nested service identity")
    return CurrentRuntimeConfig(
        config_hash=response.config_hash,
        config=response,
    )
