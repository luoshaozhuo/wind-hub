"""Configuration RPC outbound adapter for the shared Deployment application."""

from __future__ import annotations

from typing import Any

import grpc

from contracts import common_pb2 as common_pb
from contracts import configuration_pb2 as configuration_pb
from contracts import configuration_pb2_grpc as configuration_rpc

_ROLES: dict[str, configuration_pb.ServiceType.ValueType] = {
    "collector-realtime": configuration_pb.SERVICE_COLLECTOR,
    "collector-reliable": configuration_pb.SERVICE_COLLECTOR,
    "sink": configuration_pb.SERVICE_SINK,
    "storage": configuration_pb.SERVICE_STORAGE,
    "commander": configuration_pb.SERVICE_COMMANDER,
    "gateway-g1": configuration_pb.SERVICE_GATEWAY,
    "gateway-g2": configuration_pb.SERVICE_GATEWAY,
    "data-generator": configuration_pb.SERVICE_DATA_GENERATOR,
    "energy-manager": configuration_pb.SERVICE_ENERGY_MANAGER,
}
_BRANCHES = {
    configuration_pb.SERVICE_COLLECTOR: "collector",
    configuration_pb.SERVICE_SINK: "sink",
    configuration_pb.SERVICE_STORAGE: "storage",
    configuration_pb.SERVICE_COMMANDER: "commander",
    configuration_pb.SERVICE_GATEWAY: "gateway",
    configuration_pb.SERVICE_DATA_GENERATOR: "data_generator",
    configuration_pb.SERVICE_ENERGY_MANAGER: "energy_manager",
}


def verify_runtime_configuration(
    endpoint: str,
    identities: list[tuple[str, str]],
    services_config: dict[str, Any],
    gateway_networks: dict[str, str],
) -> str:
    """Check live DTO identity, bind safety and both sides of the Configuration hash."""
    with grpc.insecure_channel(endpoint) as channel:
        stub = configuration_rpc.ConfigurationServiceStub(channel)
        info = stub.GetDatabaseInfo(common_pb.Empty(), timeout=10)
        if not info.ready or len(info.config_hash) != 64:
            raise ValueError("Configuration is not READY or has no stable Hash")
        expected_hash = info.config_hash
        for service_id, service_name in identities:
            role = _ROLES[service_name]
            response = stub.GetServiceRuntimeConfig(
                configuration_pb.GetServiceRuntimeConfigRequest(
                    service_id=service_id,
                    service_type=role,
                ),
                timeout=15,
            )
            if response.service_id != service_id or response.service_type != role:
                raise ValueError(f"Configuration returned a mismatched service: {service_id}")
            branch = _BRANCHES[role]
            if response.WhichOneof("config") != branch:
                raise ValueError(f"Configuration has no {branch} DTO for {service_id}")
            bind_host = getattr(response, branch).service.bind_host
            if bind_host in {"127.0.0.1", "::1", "localhost"} or not bind_host:
                raise ValueError(
                    f"{service_id}: loopback gRPC bind address is unreachable from "
                    "the Docker management bridge; provision Configuration first"
                )
            if role == configuration_pb.SERVICE_GATEWAY:
                network_name = gateway_networks[service_name]
                network = services_config[service_name].get("networks", {}).get(
                    network_name, {}
                )
                industrial_ip = network.get("ipv4_address")
                opposite_network = next(
                    value for name, value in gateway_networks.items() if name != service_name
                )
                if opposite_network in services_config[service_name].get("networks", {}):
                    raise ValueError(
                        f"{service_id}: Gateway role cannot attach to {opposite_network}"
                    )
                if not isinstance(industrial_ip, str) or not industrial_ip:
                    raise ValueError(f"{service_id}: missing {network_name} industrial address")
                for task in response.gateway.tasks:
                    if task.effective_enabled and task.listen_host != industrial_ip:
                        raise ValueError(
                            f"{service_id} Task {task.id} must bind {industrial_ip} "
                            f"on {network_name}; configured {task.listen_host!r}"
                        )
        latest = stub.GetDatabaseInfo(common_pb.Empty(), timeout=10)
        if not latest.ready or latest.config_hash != expected_hash:
            raise ValueError("Configuration changed during deployment preflight")
    return expected_hash


def check_hash(endpoint: str, expected_hash: str) -> None:
    """Reject a changed Configuration hash immediately before Docker mutation."""
    with grpc.insecure_channel(endpoint) as channel:
        info = configuration_rpc.ConfigurationServiceStub(channel).GetDatabaseInfo(
            common_pb.Empty(), timeout=10
        )
    if not info.ready or info.config_hash != expected_hash:
        raise ValueError("Configuration changed before deployment")
