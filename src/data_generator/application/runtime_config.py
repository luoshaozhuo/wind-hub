"""Generator scenario and plan value objects shared by application and adapters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class GeneratorScenario:
    task_id: str
    scenario: dict[str, Any]
    model_parameters: dict[str, Any]
    enabled: bool


@dataclass(frozen=True, slots=True)
class GeneratorRoute:
    id: str
    device_id: str
    gateway_hostname: str
    gateway_port: int
    effective_enabled: bool


@dataclass(frozen=True, slots=True)
class GeneratorPlan:
    service_id: str
    farm_id: str
    bind_address: str
    config_revision: int
    config_hash: str
    settings: dict[str, Any]
    scenarios: tuple[GeneratorScenario, ...]
    gateway_routes: tuple[GeneratorRoute, ...]


