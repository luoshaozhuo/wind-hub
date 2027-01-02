"""Resolve current Generator Tasks into existing physical and random Scenario objects."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.domain import DeviceId
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.runtime_config import GeneratorPlan
from data_generator.domain.model import GeneratorError, OutputMapping, OutputTarget
from data_generator.domain.scenario import Scenario
from data_generator.domain.services.random import validate_rule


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
    point_models = model_parameters.get("point_models", {})
    if not isinstance(point_models, dict):
        raise GeneratorError("model_parameters.point_models must be a mapping")
    devices: list[str] = []
    points: dict[tuple[str, str], dict[str, Any]] = {}
    bindings: dict[str, dict[str, Any]] = {}
    models: dict[str, dict[str, Any]] = {}
    device_points: dict[str, set[str]] = {}
    shared_metadata: dict[tuple[str, str, str], dict[str, Any]] = {}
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
                "physical",
                "random",
            }:
                raise GeneratorError("Scenario model must declare physical or random kind")
            models[reference] = definition
        elif raw["source"].get("kind") not in {"replay", "csv"}:
            raise GeneratorError("simulation Device must have an explicit model_ref")
        selected = item.get("points")
        if selected is None:
            selected = [{"point_id": name} for name in table.points]
        if not isinstance(selected, list) or not selected:
            raise GeneratorError("Scenario Device selected points must be a nonempty list")
        device_points[device_id] = set()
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
            template = point_models.get(point_id, {})
            if not isinstance(template, dict):
                raise GeneratorError("invalid per-point physical model binding")
            name = point_config.get("variable_id") or template.get("variable_id") or point_id
            if not isinstance(name, str) or not name:
                raise GeneratorError("physical output variable_id must be nonempty")
            device_points[device_id].add(point_id)
            data_type = shared.business_points[point.business_point_id].data_type.value
            signature = (point_id, name, data_type)
            # 模板只按点名定义。不同编码的 IEC104 测点仍逐个验证。
            if (
                definition is not None
                and definition["kind"] == "physical"
                and table.protocol.name != "iec104"
            ):
                shared_point = shared_metadata.get(signature)
                if shared_point is not None:
                    points[key] = shared_point
                    continue
            metadata: dict[str, Any] = {
                "data_type": data_type,
                "variable_id": name,
            }
            # IEC104 scaled monitoring carries a signed 16-bit *raw* count.
            # Physical models provide SI-valued engineering results; preserve
            # the existing PointTable unit/scale contract at this boundary.
            asdu_type = (
                point.ext.get("type_id", point.ext.get("type"))
                if table.protocol.name == "iec104"
                else None
            )
            if definition is not None and definition["kind"] == "physical":
                if asdu_type in {"M_ME_NB_1", "M_ME_TE_1"}:
                    if metadata["data_type"] not in {"int16", "int32", "int64"}:
                        raise GeneratorError("IEC104 scaled monitoring requires signed integer")
                    metadata["iec104_scaled"] = {
                        "scale": point.scale * point.source_unit.scale_to_base,
                        "offset": (
                            point.offset * point.source_unit.scale_to_base
                            + point.source_unit.offset_to_base
                        ),
                    }
                elif asdu_type in {"M_ME_NC_1", "M_ME_TF_1", "C_SE_NC_1"}:
                    if metadata["data_type"] not in {"float32", "float64"}:
                        raise GeneratorError("IEC104 floating ASDU requires float output")
                    metadata["iec104_float"] = {
                        "scale": point.scale * point.source_unit.scale_to_base,
                        "offset": (
                            point.offset * point.source_unit.scale_to_base
                            + point.source_unit.offset_to_base
                        ),
                    }
                elif asdu_type in {"M_SP_NA_1", "M_SP_TB_1"}:
                    if metadata["data_type"] != "bool":
                        raise GeneratorError("IEC104 single-point monitoring requires bool")
                    metadata["iec104_single"] = True
            derived = template.get("derived")
            if derived is not None:
                if definition is None or definition["kind"] != "physical":
                    raise GeneratorError("derived telemetry requires a physical model")
                if not isinstance(derived, dict) or set(derived) != {
                    "gain",
                    "offset",
                    "amplitude",
                    "period_seconds",
                    "phase",
                }:
                    raise GeneratorError("invalid derived physical sensor declaration")
                if any(
                    type(value) not in (int, float) or not math.isfinite(float(value))
                    for value in derived.values()
                ):
                    raise GeneratorError("derived physical sensor coefficients must be finite")
                if derived["period_seconds"] <= 0 or derived["amplitude"] < 0:
                    raise GeneratorError("invalid derived sensor modulation")
                if metadata["data_type"] not in {"float32", "float64"}:
                    raise GeneratorError("derived physical sensor must have float output")
                metadata["derived"] = dict(derived)
            if definition is not None and definition["kind"] == "random":
                rule = definition.get("rules", {}).get(point_id)
                if not isinstance(rule, dict):
                    raise GeneratorError("random model lacks a configured point rule")
                validate_rule(rule, metadata["data_type"])
                seed = definition.get("seed", 0)
                if type(seed) is not int:
                    raise GeneratorError("random model seed must be integer")
                metadata["model"] = {"kind": "random", "seed": seed, **rule}
            if derived is not None and table.protocol.name != "iec104":
                shared_metadata[signature] = metadata
            points[key] = metadata
        if reference is not None:
            bindings[device_id] = {"device_id": device_id, "model_ref": reference}
        devices.append(device_id)
    if not points:
        raise GeneratorError("Scenario has no configured Device points")
    # Per-point templates must bind a real PointTable member of this scenario.
    selected_point_ids = {point_id for _device_id, point_id in points}
    if set(point_models) - selected_point_ids:
        raise GeneratorError("point_models defines points absent from the active scenario")

    gateways: dict[str, str] = {}
    mappings: list[OutputMapping] = []
    target_ids: set[OutputTarget] = set()
    for route in raw.get("gateways", []):
        if not isinstance(route, dict):
            raise GeneratorError("invalid Scenario Gateway route")
        gateway_id = route.get("gateway_id")
        source_device = route.get("device_id")
        if not isinstance(gateway_id, str) or not isinstance(source_device, str):
            raise GeneratorError("invalid Scenario Gateway route identity")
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
        mapping_policy = route.get("variable_mapping_policy", "device_point")
        if mapping_policy not in {"device_point", "point_name"}:
            raise GeneratorError("unknown Gateway variable naming policy")
        variable_map = route.get("variable_mapping", {})
        if not isinstance(variable_map, dict):
            raise GeneratorError("Gateway variable_mapping must be an object")
        selected = device_points[source_device]
        if set(variable_map) - selected:
            raise GeneratorError("Gateway maps a point not present in Scenario")
        for point_id in sorted(selected):
            default_name = (
                point_id if mapping_policy == "point_name" else f"{source_device}.{point_id}"
            )
            explicit = variable_map.get(point_id, default_name)
            names = [explicit] if isinstance(explicit, str) else explicit
            if (
                not isinstance(names, list)
                or not names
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


def generator_settings(
    plan: GeneratorPlan,
    shared: Any,
) -> CurrentGeneratorSettings:
    """Build physical scenarios from a validated plan and immutable domain."""
    routes = {route.id: route for route in plan.gateway_routes}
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
        for entry in plan.scenarios
        if entry.enabled
    }
    return CurrentGeneratorSettings(
        service=settings,
        scenarios=scenarios,
        revision=plan.config_hash,
        shared=shared,
        root=Path("/app/data/data-generator"),
    )
