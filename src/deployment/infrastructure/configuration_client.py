"""Configuration RPC outbound adapter for the shared Deployment application."""

from __future__ import annotations

import time
from pathlib import PurePosixPath
from typing import Any

import grpc

from contracts import common_pb2 as common_pb
from contracts import configuration_pb2 as configuration_pb
from contracts import configuration_pb2_grpc as configuration_rpc
from core.infrastructure.runtime_config import validate_runtime_binding
from core.infrastructure.service_endpoint import validate_service_endpoint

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
    "energy-evaluator": configuration_pb.SERVICE_ENERGY_EVALUATOR,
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
            bind_host = validate_runtime_binding(response, role, service_id)
            if response.config_hash != expected_hash:
                raise ValueError(f"Configuration hash changed for {service_id}")
            if bind_host in {"127.0.0.1", "::1", "localhost"} or not bind_host:
                raise ValueError(
                    f"{service_id}: loopback gRPC bind address is unreachable from "
                    "the Docker management bridge; provision Configuration first"
                )
            _verify_dependencies(response, services_config[service_name]["environment"])
            if role == configuration_pb.SERVICE_ENERGY_EVALUATOR:
                _check_evaluator(response, services_config[service_name])
            if role == configuration_pb.SERVICE_GATEWAY:
                network_name = gateway_networks[service_name]
                network = services_config[service_name].get("networks", {}).get(network_name, {})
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


def _verify_dependencies(
    response: configuration_pb.ServiceRuntimeConfigResponse, env: dict[str, Any]
) -> None:
    """核查当前授权的实例、逻辑资源和凭据，只处理本服务的消费关系。"""
    now = time.time_ns() // 1_000_000
    policies = {p.id: p for p in response.policies}
    if len(policies) != len(response.policies):
        raise ValueError("duplicate runtime resource identity")
    active: set[tuple[str, str]] = set()
    for policy in policies.values():
        if not policy.enabled or not policy.HasField("binding_spec"):
            continue
        b = policy.binding_spec
        if not policy.from_ms <= now or (policy.HasField("to_ms") and policy.to_ms <= now):
            continue
        r = policies.get(b.resource_id)
        if (
            b.consumer != response.service_id
            or not b.purpose
            or not r
            or not r.enabled
            or r.farm_id != policy.farm_id
            or not r.HasField("resource_spec")
            or not r.resource_spec.infrastructure_id
            or r.from_ms > now
            or (r.HasField("to_ms") and r.to_ms <= now)
        ):
            raise ValueError("invalid active resource binding")
        if b.credential_ref:
            scheme, _, name = b.credential_ref.partition(":")
            if scheme != "env" or not name.isidentifier() or not env.get(name):
                raise ValueError("missing bound service credential")
        resource = r.resource_spec
        if resource.kind == "redis":
            if not resource.HasField("db_index") or not resource.key_prefix.strip():
                raise ValueError("missing Redis logical database or prefix")
            if (
                response.service_type
                in {configuration_pb.SERVICE_ENERGY_MANAGER, configuration_pb.SERVICE_COMMANDER}
                and b.access != "read"
            ):
                raise ValueError("control service requires read-only Redis")
            if resource.sink_id and b.access == "read":
                active.add((resource.infrastructure_id, resource.delivery_id))
    if response.HasField("energy_manager"):
        dto = response.energy_manager
        if any(point.redis_key for point in dto.point_bindings) and len(active) != 1:
            raise ValueError("missing or ambiguous EM delivery")
    if response.HasField("commander") and active and not env.get("WIND_HUB_COMMANDER_SINK_IDS"):
        raise ValueError("missing Commander Sink linkage")
    for role in ("EM", "COMMANDER"):
        if not response.HasField("energy_manager" if role == "EM" else "commander"):
            continue
        token = env.get(f"WIND_HUB_STORAGE_{role}_TOKEN")
        endpoint = env.get("WIND_HUB_TRACE_ENDPOINT")
        if endpoint or token:
            if not isinstance(endpoint, str):
                raise ValueError("missing trace endpoint")
            validate_service_endpoint(endpoint)
            if not isinstance(token, str) or len(token) < 32 or not token.isascii() or " " in token:
                raise ValueError("incomplete trace producer binding")
    if (
        response.HasField("storage")
        and any(env.get(f"WIND_HUB_STORAGE_{role}_TOKEN") for role in ("EM", "COMMANDER"))
        and env.get("WIND_HUB_TRACE_FARM_ID") not in {f.farm_id for f in response.storage.farms}
    ):
        raise ValueError("trace farm outside Storage scope")


def _check_evaluator(
    response: configuration_pb.ServiceRuntimeConfigResponse, service: dict[str, Any]
) -> None:
    """只核验受管身份和卷，不向日志或异常输出凭据。"""
    env = service["environment"]
    dto = response.energy_evaluator
    if not str(env.get("WIND_HUB_DEPLOYMENT_DOMAIN") or "").strip():
        raise ValueError("EE deployment domain required")
    if (
        any(task.enabled for task in dto.tasks)
        and not str(env.get("WIND_HUB_EE_SINK_IDS") or "").strip()
    ):
        raise ValueError("EE Sink bindings required")
    tokens = [
        env.get(f"WIND_HUB_ENERGY_EVALUATOR_{role}_TOKEN")
        for role in ("QUERY", "CONFIG", "TASK", "REVIEW", "ADOPT")
    ]
    if dto.options.HasField("energy_manager_id"):
        validate_service_endpoint(str(env.get("WIND_HUB_EE_EM_ENDPOINT") or ""))
        tokens.append(env.get("WIND_HUB_ENERGY_MANAGER_QUERY_TOKEN"))
    if dto.options.HasField("storage_id"):
        tokens.extend(
            [
                env.get("WIND_HUB_STORAGE_EE_TOKEN"),
                env.get("WIND_HUB_ENERGY_EVALUATOR_REPLAY_TOKEN"),
            ]
        )
    if any(
        not isinstance(t, str) or len(t) < 32 or not t.isascii() or not t.isprintable() or " " in t
        for t in tokens
    ) or len(set(tokens)) != len(tokens):
        raise ValueError("EE independent credentials required")
    path = PurePosixPath(dto.options.result_path)
    mounts = [
        m
        for m in service.get("volumes", [])
        if isinstance(m, dict)
        and m.get("type") == "volume"
        and m.get("source")
        and not m.get("read_only")
        and m.get("target") == "/var/lib/windhub/ee"
    ]
    if (
        len(mounts) != 1
        or ".." in path.parts
        or PurePosixPath("/var/lib/windhub/ee") not in path.parents
    ):
        raise ValueError("EE result database must use its dedicated writable volume")
