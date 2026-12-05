"""Immutable Core Domain graph constructed only from typed current Configuration."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from core.domain import (
    BusinessPoint,
    BusinessPointId,
    DeviceGroup,
    DeviceGroupId,
    DeviceModel,
    DeviceModelId,
    DeviceType,
    DeviceTypeId,
    PointTable,
    PointTableId,
    Site,
)
from core.domain.unit import UnitCatalog


@dataclass(frozen=True, slots=True)
class SharedDomainSnapshot:
    """Resolved Core entities with no tasks, sinks, or process settings."""

    site: Site
    device_types: Mapping[DeviceTypeId, DeviceType]
    device_models: Mapping[DeviceModelId, DeviceModel]
    device_groups: Mapping[DeviceGroupId, DeviceGroup]
    point_tables: Mapping[PointTableId, PointTable]
    units: UnitCatalog
    business_points: Mapping[BusinessPointId, BusinessPoint]
    revision: str

    def __post_init__(self) -> None:
        """Detach and freeze every public index of the typed snapshot."""
        for name in (
            "device_types",
            "device_models",
            "device_groups",
            "point_tables",
            "business_points",
        ):
            object.__setattr__(
                self,
                name,
                MappingProxyType(dict(getattr(self, name))),
            )
