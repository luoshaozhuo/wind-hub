"""Immutable configuration-bound scenario and service settings domain objects."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from data_generator.domain.model import OutputMapping, OutputTarget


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

    output_routes: tuple[tuple[tuple[str, str], OutputTarget], ...] = field(
        init=False, repr=False, compare=False
    )

    direct_gateway: str = field(init=False, default="", repr=False, compare=False)
    direct_names: tuple[str, ...] = field(init=False, default=(), repr=False, compare=False)
    direct_ids: tuple[str, ...] = field(init=False, default=(), repr=False, compare=False)
    direct_targets: tuple[OutputTarget, ...] = field(
        init=False, default=(), repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """随不可变场景建立同序输出索引，场景替换时自动重建。"""
        object.__setattr__(
            self,
            "output_routes",
            tuple(((m.device_id, m.point_id), m.target) for m in self.mappings),
        )

        if self.mappings:
            first = self.mappings[0]
            if all(
                m.device_id == first.device_id and m.target.gateway_id == first.target.gateway_id
                for m in self.mappings
            ):
                object.__setattr__(self, "direct_gateway", first.target.gateway_id)
                object.__setattr__(self, "direct_names", tuple(m.point_id for m in self.mappings))
                object.__setattr__(
                    self, "direct_ids", tuple(m.target.variable_id for m in self.mappings)
                )
                object.__setattr__(self, "direct_targets", tuple(m.target for m in self.mappings))
