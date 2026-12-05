"""Immutable configuration-bound scenario and service settings domain objects."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from data_generator.domain.model import GeneratorError, OutputMapping


@dataclass(frozen=True, slots=True)
class Scenario:
    scenario_id: str
    version: str
    description: str
    source: dict[str, Any]
    devices: tuple[str, ...]
    points: dict[tuple[str, str], dict[str, Any]]
    mappings: tuple[OutputMapping, ...]
    gateways: dict[str, str]
    models: dict[str, dict[str, Any]] = field(default_factory=dict)
    weather: dict[str, dict[str, Any]] = field(default_factory=dict)
    bindings: dict[str, dict[str, Any]] = field(default_factory=dict)


def resolve_history(root: Path, relative: str) -> Path:
    if not relative or Path(relative).is_absolute():
        raise GeneratorError("history path must be relative")
    base = (root / "history").resolve()
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(base):
        raise GeneratorError("history path escapes authorized history directory")
    return candidate
