"""Convert Configuration Protobuf DTO into validated Generator plans."""

from __future__ import annotations

import json

from contracts.scalar_codec import decode_scalar
from core.configuration.shared_snapshot import SharedDomainSnapshot
from core.configuration.typed_domain import build_runtime_domain
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from data_generator.application.runtime_config import (
    GeneratorPlan,
    GeneratorRoute,
    GeneratorScenario,
)


def generator_plan(source: CurrentRuntimeConfig) -> GeneratorPlan:
    """Reject malformed scenarios before the simulation runtime is mutated."""
    response = source.config
    if response.WhichOneof("config") != "data_generator":
        raise ValueError("Data Generator DTO expected")
    dto = response.data_generator
    if dto.service.service_id != response.service_id or dto.service.farm_id != dto.farm.farm_id:
        raise ValueError("Data Generator service/Farm identity mismatch")
    settings = {item.column: decode_scalar(item.value) for item in dto.service_parameters.fields}
    required_settings = {
        "output_max_inflight",
        "output_grpc_timeout_s",
        "buffer_max_batches",
        "max_points_per_batch",
        "replay_read_batch_size",
        "recording_enabled",
        "recording_directory",
    }
    if not required_settings.issubset(settings):
        raise ValueError("Data Generator service settings are incomplete")
    devices = {device.device_id: device for device in dto.devices}
    gateway_routes = {task.id: task for task in dto.gateway_tasks}
    tables = {table.table_name: table for table in dto.point_tables}
    if (
        len(devices) != len(dto.devices)
        or len(gateway_routes) != len(dto.gateway_tasks)
        or len(tables) != len(dto.point_tables)
    ):
        raise ValueError("Generator resources contain duplicate identities")
    scenarios: list[GeneratorScenario] = []
    ids: set[str] = set()
    for task in dto.tasks:
        if task.id in ids or task.generator_id != response.service_id:
            raise ValueError("invalid or duplicated Generator Task")
        ids.add(task.id)
        try:
            scenario = json.loads(task.scenario_json)
            parameters = json.loads(task.model_parameters_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid Scenario JSON for Task {task.id}") from exc
        if not isinstance(scenario, dict) or not isinstance(parameters, dict):
            raise ValueError("scenario and model_parameters must be JSON objects")
        if scenario.get("scenario_id") not in (None, task.id):
            raise ValueError("Scenario identity must be the Generator Task ID")
        for entry in scenario.get("devices", []):
            if not isinstance(entry, dict):
                raise ValueError("invalid Generator Scenario device item")
            device_id = entry.get("device_id")
            if not isinstance(device_id, str):
                raise ValueError("Generator Scenario device is outside its Farm")
            device = devices.get(device_id)
            if device is None or device.farm_id != dto.farm.farm_id:
                raise ValueError("Generator Scenario device is outside its Farm")
            table = tables.get(device.point_table_name)
            if table is None or table.protocol != device.protocol:
                raise ValueError("Generator Scenario PointTable reference is invalid")
            names = {point.point_name for point in table.points}
            selected = entry.get("points")
            if selected is None:
                if not names:
                    raise ValueError("Generator Scenario PointTable has no points")
                continue
            if not isinstance(selected, list) or not selected:
                raise ValueError("Generator Scenario requires nonempty selected points")
            point_ids: list[str] = []
            for item in selected:
                if not isinstance(item, dict) or not isinstance(item.get("point_id"), str):
                    raise ValueError("Generator Scenario point must define a point_id")
                point_ids.append(item["point_id"])
            if len(point_ids) != len(set(point_ids)) or not set(point_ids).issubset(names):
                raise ValueError("Generator Scenario references invalid or repeated point IDs")
        for route in scenario.get("gateways", []):
            if not isinstance(route, dict):
                raise ValueError("Generator Gateway binding is not an object")
            gateway_id = route.get("gateway_id")
            if not isinstance(gateway_id, str):
                raise ValueError("Generator Scenario Gateway route is missing or disabled")
            gateway = gateway_routes.get(gateway_id)
            if gateway is None or not gateway.effective_enabled:
                raise ValueError("Generator Scenario Gateway route is missing or disabled")
            expected_endpoint = f"{gateway.gateway_hostname}:{gateway.gateway_port}"
            if route.get("endpoint") not in (None, expected_endpoint):
                raise ValueError("Generator Gateway endpoint conflicts with Configuration")
        scenarios.append(
            GeneratorScenario(
                task_id=task.id,
                scenario=scenario,
                model_parameters=parameters,
                enabled=bool(task.effective_enabled),
            )
        )
    return GeneratorPlan(
        service_id=response.service_id,
        farm_id=dto.farm.farm_id,
        bind_address=f"{dto.service.bind_host}:{dto.service.port}",
        config_revision=source.revision,
        config_hash=source.config_hash,
        settings=settings,
        scenarios=tuple(scenarios),
        gateway_routes=tuple(
            GeneratorRoute(
                id=route.id,
                device_id=route.device_id,
                gateway_hostname=route.gateway_hostname,
                gateway_port=route.gateway_port,
                effective_enabled=bool(route.effective_enabled),
            )
            for route in dto.gateway_tasks
        ),
    )


def generator_shared_domain(
    source: CurrentRuntimeConfig,
    plan: GeneratorPlan,
) -> SharedDomainSnapshot:
    """Translate Configuration device and point wire DTOs at infrastructure boundary."""
    used_ids = {
        entry["device_id"]
        for item in plan.scenarios
        for entry in item.scenario.get("devices", [])
        if isinstance(entry, dict) and isinstance(entry.get("device_id"), str)
    }
    dto = source.config.data_generator
    return build_runtime_domain(
        farm_id=plan.farm_id,
        revision=plan.config_hash,
        devices_source=dto.devices,
        point_tables_source=dto.point_tables,
        enabled_ids=frozenset(used_ids),
    )
