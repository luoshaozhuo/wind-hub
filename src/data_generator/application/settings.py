"""Resolve current Generator Tasks into existing physical and random Scenario objects."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.configuration.typed_domain import build_runtime_domain
from core.domain import DeviceId
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from data_generator.application.model.random import validate_rule
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.runtime_config import generator_plan
from data_generator.domain.model import GeneratorError, OutputMapping, OutputTarget
from data_generator.domain.scenario import Scenario


@dataclass(frozen=True, slots=True)
class CurrentGeneratorSettings:
    """Runtime-owned configuration without YAML provenance or snapshot paths."""

    service: dict[str, Any]
    scenarios: dict[str, Scenario]
    revision: str
    shared: Any
    root: Path


def _scenario(
    raw: dict[str, Any],
    model_parameters: dict[str, Any],
    *,
    task_id: str,
    shared: Any,
    routes: dict[str, Any],
) -> Scenario:
    if not isinstance(raw.get("source"), dict):
        raise GeneratorError("Scenario must define its source")
    definitions = model_parameters.get("models", raw.get("models", {}))
    if not isinstance(definitions, dict):
        raise GeneratorError("model_parameters.models must be an object")
    devices: list[str] = []
    points: dict[tuple[str, str], dict[str, Any]] = {}
    bindings: dict[str, dict[str, Any]] = {}
    models: dict[str, dict[str, Any]] = {}
    for item in raw.get("devices", []):
        if not isinstance(item, dict):
            raise GeneratorError("invalid Scenario Device entry")
        device_id = item.get("device_id")
        if not isinstance(device_id, str) or device_id in devices:
            raise GeneratorError("duplicate or invalid Scenario Device")
        device = shared.site.devices.get(DeviceId(device_id))
        if device is None or not device.enabled:
            raise GeneratorError("Generator Scenario references unavailable Device")
        model = shared.device_models[device.device_model_id]
        table = shared.point_tables[model.point_table_id]
        reference = item.get("model_ref")
        definition: dict[str, Any] | None = None
        if reference is not None:
            if not isinstance(reference, str) or reference not in definitions:
                raise GeneratorError("Scenario Device model_ref is invalid")
            definition = definitions[reference]
            if not isinstance(definition, dict) or definition.get("kind") not in {
                "physical", "random"
            }:
                raise GeneratorError("Scenario model must declare physical or random kind")
            models[reference] = definition
        elif raw["source"].get("kind") not in {"replay", "csv"}:
            raise GeneratorError("simulation Device must have an explicit model_ref")
        selected = item.get("points")
        if selected is None:
            selected = [{"point_id":name} for name in table.points]
        if not isinstance(selected, list) or not selected:
            raise GeneratorError("Scenario Device selected points must be a nonempty list")
        for point_config in selected:
            if not isinstance(point_config, dict):
                raise GeneratorError("Scenario Device Point must be a typed object")
            point_id = point_config.get("point_id")
            if not isinstance(point_id, str) or point_id not in table.points:
                raise GeneratorError("Scenario references unknown PointTable point")
            key = device_id, point_id
            if key in points:
                raise GeneratorError("duplicate Scenario Device/Point")
            point = table.points[point_id]
            metadata: dict[str, Any] = {
                "data_type": shared.business_points[point.business_point_id].data_type.value,
                # 点名与物理模型输出键的桥接：未显式绑定时点名即模型输出键。
                "variable_id": str(point_config.get("variable_id") or point_id),
            }
            if definition is not None and definition["kind"] == "random":
                rule = definition.get("rules", {}).get(point_id)
                if not isinstance(rule, dict):
                    raise GeneratorError("random model lacks a configured point rule")
                validate_rule(rule, metadata["data_type"])
                seed = definition.get("seed", 0)
                if type(seed) is not int:
                    raise GeneratorError("random model seed must be integer")
                metadata["model"] = {"kind": "random", "seed": seed, **rule}
            points[key] = metadata
        if reference is not None:
            bindings[device_id] = {"device_id": device_id, "model_ref": reference}
        devices.append(device_id)
    if not points:
        raise GeneratorError("Scenario has no configured Device points")

    gateways: dict[str, str] = {}
    mappings: list[OutputMapping] = []
    target_ids: set[OutputTarget] = set()
    for route in raw.get("gateways", []):
        if not isinstance(route, dict):
            raise GeneratorError("invalid Scenario Gateway route")
        gateway_id = route.get("gateway_id")
        source_device = route.get("device_id")
        gateway = routes.get(gateway_id)
        if gateway is None or not gateway.effective_enabled:
            raise GeneratorError("Gateway route is unknown or disabled")
        if source_device not in devices or gateway.device_id != source_device:
            raise GeneratorError("Scenario Gateway must target the same Device")
        if gateway_id in gateways:
            raise GeneratorError("duplicate Gateway route")
        endpoint = f"{gateway.gateway_hostname}:{gateway.gateway_port}"
        if route.get("endpoint") not in (None, endpoint):
            raise GeneratorError("Gateway endpoint conflicts with Configuration")
        gateways[gateway_id] = endpoint
        variable_map = route.get("variable_mapping", {})
        if not isinstance(variable_map, dict):
            raise GeneratorError("Gateway variable_mapping must be an object")
        selected = {
            point for device, point in points if device == source_device
        }
        if set(variable_map) - selected:
            raise GeneratorError("Gateway maps a point not present in Scenario")
        for point_id in sorted(selected):
            explicit = variable_map.get(point_id, f"{source_device}.{point_id}")
            names = [explicit] if isinstance(explicit, str) else explicit
            if (
                not isinstance(names, list) or not names
                or any(not isinstance(name, str) or not name.strip() for name in names)
            ):
                raise GeneratorError("Gateway variable mapping is invalid")
            for variable_id in names:
                target = OutputTarget(gateway_id, variable_id)
                if target in target_ids:
                    raise GeneratorError("duplicate Generator Gateway output target")
                target_ids.add(target)
                mappings.append(OutputMapping(source_device, point_id, target))
    if not mappings:
        raise GeneratorError("Generator Scenario has no authorized Gateway output")
    if set(points) - {(item.device_id, item.point_id) for item in mappings}:
        raise GeneratorError("Scenario point is not bound to a Gateway output")
    weather = model_parameters.get("weather", raw.get("weather", {}))
    if not isinstance(weather, dict):
        raise GeneratorError("Scenario weather must be an object")
    version = raw.get("version")
    if not isinstance(version, str) or not version:
        raise GeneratorError("Scenario version is required")
    scenario = Scenario(
        scenario_id=task_id,
        version=version,
        description=str(raw.get("description", "")),
        source=raw["source"],
        devices=tuple(devices),
        points=points,
        mappings=tuple(mappings),
        gateways=gateways,
        models=models,
        weather=weather,
        bindings=bindings,
    )
    if any(entry.get("kind") == "physical" for entry in models.values()):
        PhysicalEngine(scenario)
    return scenario


def generator_settings(source: CurrentRuntimeConfig) -> CurrentGeneratorSettings:
    """Build physical-simulation objects without manufacturing YAML references."""
    plan = generator_plan(source)
    dto = source.config.data_generator
    used_ids: set[str] = set()
    for item in plan.scenarios:
        for entry in item.scenario.get("devices", []):
            if isinstance(entry, dict) and isinstance(entry.get("device_id"), str):
                used_ids.add(entry["device_id"])
    shared = build_runtime_domain(
        farm_id=plan.farm_id,
        revision=plan.config_hash,
        devices_source=dto.devices,
        point_tables_source=dto.point_tables,
        enabled_ids=frozenset(used_ids),
    )
    routes = {route.id: route for route in dto.gateway_tasks}
    settings = {
        "service_id": plan.service_id,
        "output": {
            "grpc_timeout_seconds": plan.settings["output_grpc_timeout_s"],
            "gateway_token_env": "WIND_HUB_GATEWAY_GENERATOR_TOKEN",
            "max_inflight": plan.settings["output_max_inflight"],
        },
        "buffer": {
            "max_points_per_batch": plan.settings["max_points_per_batch"],
        },
        "recording": {
            "enabled": bool(plan.settings["recording_enabled"]),
            "directory": plan.settings["recording_directory"],
        },
        "security": {
            "callers": [
                {
                    "caller_id": "gateway",
                    "token_env": "WIND_HUB_GENERATOR_GATEWAY_TOKEN",
                    "permissions": ["variables_read", "variables_update"],
                },
                {
                    "caller_id": "cli",
                    "token_env": "WIND_HUB_GENERATOR_CLI_TOKEN",
                    "permissions": ["variables_read", "generation_manage"],
                },
            ]
        },
    }
    scenarios = {
        entry.task_id: _scenario(
            entry.scenario,
            entry.model_parameters,
            task_id=entry.task_id,
            shared=shared,
            routes=routes,
        )
        for entry in plan.scenarios if entry.enabled
    }
    recording_directory = Path(plan.settings["recording_directory"])
    if not recording_directory.is_absolute():
        raise GeneratorError("recording_directory must be absolute")
    return CurrentGeneratorSettings(
        service=settings,
        scenarios=scenarios,
        revision=plan.config_hash,
        shared=shared,
        root=recording_directory.parent,
    )
