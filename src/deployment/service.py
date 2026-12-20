"""Shared Deployment application: preflight, Compose ownership and lifecycle.

Not a daemon, HTTP server, RPC provider or independent configuration store.
CLI and Web Server use this single implementation.
"""

from __future__ import annotations

import fcntl
import json
import subprocess
from functools import partial
from pathlib import Path
from typing import Any

import grpc
import yaml

from deployment.application.use_cases.lifecycle import HostExecutionError as HostExecutionError
from deployment.application.use_cases.lifecycle import execute
from deployment.application.use_cases.lifecycle import execute_hosts as execute_hosts
from deployment.application.use_cases.plan import build_plan
from deployment.domain.services.policy import _BUSINESS, validate_installation
from deployment.domain.services.policy import DeploymentError as DeploymentError
from deployment.domain.services.policy import DeploymentExecutionError as DeploymentExecutionError
from deployment.domain.services.policy import EngineUnavailableError as EngineUnavailableError
from deployment.domain.services.policy import deployment_order as deployment_order
from deployment.domain.services.policy import (
    validate_service_selection as validate_service_selection,
)
from deployment.infrastructure import configuration_client
from deployment.infrastructure.adapters.outbound.docker import (
    _check_local_business_owners,
    _check_occupied,
    _container,
    _docker,
    _engine,
    _execute_compose,
    change,
    remove_created,
    resolved_services,
)
from deployment.infrastructure.config.settings import DeploymentSettings as DeploymentSettings
from deployment.infrastructure.config.settings import _bind_identity, _fingerprints


def verify_domain_owners(
    settings: DeploymentSettings, local: dict[str, str], remote: dict[str, str]
) -> None:
    """逐引擎核对已安装的业务实例，包含已停止容器，不能据离线状态推断迁移。"""
    command, _ = _business_compose_command(settings, require_business=False)
    docker = _engine(command)
    if (
        not settings.engine_id
        or _docker([*docker, "info", "--format", "{{.ID}}"]) != settings.engine_id
    ):
        raise DeploymentError("unexpected domain engine")
    try:
        _check_local_business_owners(
            {k: v for k, v in local.items() if k in _BUSINESS},
            docker,
            remote={k: v for k, v in remote.items() if k in _BUSINESS},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise EngineUnavailableError("domain ownership preflight failed") from exc


def _configuration_ready(settings: DeploymentSettings, selected: list[str]) -> str:
    """Check the resolved Compose identities against authoritative Configuration DTOs."""
    command, _ = _business_compose_command(settings)
    try:
        services_config = resolved_services(command)
        gateway_networks = {
            "gateway-g1": "plant_control",
            "gateway-g2": "device_field",
        }
        if all(name in services_config for name in gateway_networks):
            gateway_ids = [
                services_config[name]["environment"]["SERVICE_ID"] for name in gateway_networks
            ]
            if not all(isinstance(value, str) and value.strip() for value in gateway_ids):
                raise ValueError("Gateway Service ID is missing")
            if len(set(gateway_ids)) != len(gateway_ids):
                raise ValueError("G1 and G2 must use distinct Service IDs")
        all_service_ids = [
            services_config[name]["environment"]["SERVICE_ID"]
            for name in sorted(set(services_config) & _BUSINESS)
        ]
        if any(not isinstance(value, str) or not value.strip() for value in all_service_ids):
            raise ValueError("business Compose contains a missing Service ID")
        if len(all_service_ids) != len(set(all_service_ids)):
            raise ValueError("business Compose has duplicate Service IDs")
        identities: list[tuple[str, str]] = []
        for name in selected:
            environment = services_config[name]["environment"]
            service_id = environment["SERVICE_ID"]
            if not isinstance(service_id, str) or not service_id.strip():
                raise ValueError(f"business Service ID is missing for {name}")
            if environment["CONFIGURATION_ENDPOINT"] != settings.configuration_endpoint:
                raise ValueError(f"Configuration endpoint mismatch for {name}")
            identities.append((service_id, name))
        if len({item[0] for item in identities}) != len(identities):
            raise ValueError("multiple business services use the same Service ID")
        _check_local_business_owners(
            {name: service_id for service_id, name in identities}, _engine(command)
        )
        return configuration_client.verify_runtime_configuration(
            settings.configuration_endpoint, identities, services_config, gateway_networks
        )
    except (
        grpc.RpcError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
        json.JSONDecodeError,
    ) as exc:
        raise DeploymentError(f"business deployment preflight failed: {exc}") from exc


def _business_compose_command(
    settings: DeploymentSettings, *, require_business: bool = True
) -> tuple[list[str], set[str]]:
    """Resolve the single authorized project and only currently defined business services."""
    compose_file = settings.compose_file
    document = yaml.safe_load(compose_file.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or not isinstance(document.get("services"), dict):
        raise DeploymentError("Compose must define a services mapping")
    env_file = compose_file.parent / ".env"
    if not env_file.is_file() or env_file.is_symlink():
        raise DeploymentError("business Compose requires a regular .env beside compose.yaml")
    defined = set(document["services"])
    available = defined & _BUSINESS
    profiles = []
    if "energy-evaluator" in available and document["services"]["energy-evaluator"].get("profiles"):
        if settings.enable_evaluator:
            profiles = ["--profile", "evaluation"]
        else:
            available.remove("energy-evaluator")
    if require_business and not available:
        raise DeploymentError("Compose has no managed business services")
    return [
        "docker",
        *([f"--context={settings.docker_context}"] if settings.docker_context else []),
        "compose",
        "-p",
        settings.project,
        "-f",
        str(compose_file),
        "--env-file",
        str(env_file),
        *profiles,
    ], available


def _guarded_business_up(
    command: list[str],
    selected: list[str],
    settings: DeploymentSettings,
    *,
    action: str = "up",
) -> None:
    """Serialize cooperating local CLI deploys and reject changed input files.

    This guards one local Compose project, not ownership across remote Docker
    hosts or independent Configuration domains.
    """
    compose_file = Path(command[command.index("-f") + 1])
    env_file = Path(command[command.index("--env-file") + 1])
    paths = (compose_file, env_file, *settings.input_files)

    with compose_file.open("rb") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        baseline = _fingerprints(paths)
        if baseline != settings._input_snapshot:
            raise DeploymentError("deployment inputs changed after caller configuration")
        _execute_compose([*command, "config", "--quiet"])
        expected_hash = _configuration_ready(settings, selected)
        if _fingerprints(paths) != baseline:
            raise DeploymentError("deployment inputs changed during preflight")
        try:
            configuration_client.check_hash(settings.configuration_endpoint, expected_hash)
        except (grpc.RpcError, ValueError, OSError) as exc:
            raise DeploymentError(f"deployment Hash recheck failed: {exc}") from exc
        if action == "start":
            _execute_compose([*command, "start", *selected])
        else:
            _execute_compose([*command, "up", "-d", "--no-deps", "--no-recreate", *selected])


def plan(settings: DeploymentSettings) -> dict[str, Any]:
    """Return only deployable business services from the declared Compose."""
    _, available = _business_compose_command(settings)
    return {"project": "windhub-business", "services": sorted(available)}


def validate(settings: DeploymentSettings) -> str:
    """Check both Compose grammar and the authoritative service DTO/Hash."""
    command, available = _business_compose_command(settings)
    _execute_compose([*command, "config", "--quiet"])
    return _configuration_ready(settings, sorted(available))


def up(names: list[str], *, all_services: bool = False, settings: DeploymentSettings) -> None:
    """Deploy selected services with the local lock and TOCTOU checks."""
    command, available = _business_compose_command(settings)
    selected = list(names)
    if all_services and selected:
        raise DeploymentError("--all cannot be combined with named services")
    if all_services:
        selected = sorted(available)
    if not selected:
        raise DeploymentError("name at least one service or use --all")
    if len(selected) != len(set(selected)) or set(selected) - available:
        raise DeploymentError("unknown, duplicate or disabled Compose business service")
    _guarded_business_up(command, selected, settings)


def operate_service(action: str, service: str, settings: DeploymentSettings) -> None:
    """Operate an authorized single business service only."""
    validate_service_selection(action, service)
    command, available = _business_compose_command(settings)
    if service not in available:
        raise DeploymentError("business service is not present in Compose")
    if action in {"up", "start"}:
        _guarded_business_up(command, [service], settings, action=action)
    elif action == "logs":
        _execute_compose([*command, "logs", "--tail", "100", "--", service])
    else:
        _execute_compose([*command, action, service])


def status(settings: DeploymentSettings) -> None:
    """Inspect only the authorized business Compose project."""
    command, _ = _business_compose_command(settings)
    _execute_compose([*command, "ps"])


def down(*, confirm: bool, settings: DeploymentSettings) -> None:
    """Remove business containers, retaining volumes and Configuration."""
    if not confirm:
        raise DeploymentError("deploy down requires explicit --yes")
    command, _ = _business_compose_command(settings)
    _execute_compose([*command, "down"])


def _managed_command(names: list[str], settings: DeploymentSettings) -> list[str]:
    """每次确认只授权一个独立项目，外部实例不属于可选集合。"""
    command, available = _business_compose_command(settings, require_business=False)
    if not names or len(names) != len(set(names)):
        raise DeploymentError("empty or duplicate selection")
    if set(names) <= available:
        return command
    if "--profile" in command:
        del command[command.index("--profile") :]
    if names == ["configuration"]:
        project, profile = "windhub-config", "configuration"
    elif set(names) <= dict(settings.managed_infrastructure).keys():
        project, profile = "windhub-infra", "infrastructure"
    else:
        raise DeploymentError("disabled, external or cross-project selection")
    command[command.index("-p") + 1] = project
    return [*command, "--profile", profile]


def managed_plan(names: list[str], settings: DeploymentSettings) -> dict[str, Any]:
    """Bind confirmation to exact images, resolved resources, instances and host."""
    command = _managed_command(names, settings)
    paths = (settings.compose_file, settings.compose_file.parent / ".env", *settings.input_files)
    if _fingerprints(paths) != settings._input_snapshot:
        raise DeploymentError("deployment inputs changed")
    rendered = _docker([*command, "config", "--format", "json"])
    manifest = json.loads(rendered)
    services = manifest["services"]
    host = _docker([*_engine(command), "info", "--format", "{{.ID}}"])
    if not host or (settings.engine_id and settings.engine_id != host):
        raise DeploymentError("unidentified Docker daemon")
    if set(names) - services.keys():
        raise DeploymentError("selected service not declared")
    limits = {n: (cpu, memory) for n, cpu, memory in settings.resource_limits}
    if limits.keys() - set(names):
        raise DeploymentError("resource budget outside selection")
    capacity = json.loads(_docker([*_engine(command), "info", "--format", "{{json .}}"]))
    if capacity.get("ID") != host:
        raise DeploymentError("Docker host changed")
    order = deployment_order(names, services)
    inputs = list(settings._input_snapshot)
    networks = {}
    for alias in sorted({k for n in names for k in services[n].get("networks", {})}):
        definition = manifest.get("networks", {}).get(alias)
        if not definition or not definition.get("external"):
            raise DeploymentError("managed install requires an existing network")
        network = json.loads(
            _docker([*_engine(command), "network", "inspect", definition["name"]])
        )[0]
        networks[alias] = (network["Id"], network["Driver"])
    return build_plan(
        names=names,
        manifest=manifest,
        host=host,
        limits=limits,
        capacity=capacity,
        order=order,
        inputs=inputs,
        networks=networks,
        command=command,
        rendered=rendered,
        managed_infrastructure=settings.managed_infrastructure,
        endpoint=settings.configuration_endpoint,
        bind=partial(_bind_identity, settings),
        inspect_image=lambda ref: _docker(
            [*_engine(command), "image", "inspect", "--format", "{{.Id}}", ref]
        ),
        container=partial(_container, command),
        occupied=partial(_check_occupied, command),
    )


def _managed(
    action: str, names: list[str], plan_digest: str, settings: DeploymentSettings
) -> dict[str, dict[str, Any]]:
    command = _managed_command(names, settings)
    with settings.compose_file.open("rb") as gate:
        fcntl.flock(gate.fileno(), fcntl.LOCK_EX)
        approved = managed_plan(names, settings)
        validate_installation(action, names, plan_digest, approved)
        if action == "create" and set(names) <= _BUSINESS:
            services = json.loads(_docker([*command, "config", "--format", "json"]))["services"]
            selected = {n: services[n]["environment"]["SERVICE_ID"] for n in names}
            if not all(selected.values()) or len(set(selected.values())) != len(selected):
                raise DeploymentError("missing or duplicate service identity")
            _check_local_business_owners(selected, _engine(command))
        if action == "start" and set(names) <= _BUSINESS:
            revision = _configuration_ready(settings, names)
            try:
                configuration_client.check_hash(settings.configuration_endpoint, revision)
            except grpc.RpcError as exc:
                raise DeploymentError("unable to confirm configuration revision") from exc
        if managed_plan(names, settings)["plan_digest"] != plan_digest:
            raise DeploymentError("deployment changed during preflight")
        return execute(
            action,
            approved,
            partial(change, command),
            partial(_container, command),
            partial(remove_created, command),
        )


def create_stopped(
    names: list[str], plan_digest: str, settings: DeploymentSettings
) -> dict[str, dict[str, Any]]:
    """Install new containers without starting or recreating existing ones."""
    return _managed("create", names, plan_digest, settings)


def start_managed(
    names: list[str], plan_digest: str, settings: DeploymentSettings
) -> dict[str, dict[str, Any]]:
    """Explicitly start installed instances after Configuration preflight."""
    return _managed("start", names, plan_digest, settings)


def stop_managed(
    names: list[str], plan_digest: str, settings: DeploymentSettings
) -> dict[str, dict[str, Any]]:
    """Disable automatic restart before a persistent stop."""
    return _managed("stop", names, plan_digest, settings)
