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
        """Validate cross-references and detach all public snapshot indexes."""
        for model_id, model in self.device_models.items():
            if model_id != model.device_model_id:
                raise ValueError("DeviceModel index identity mismatch")
            if model.device_type_id not in self.device_types:
                raise ValueError("DeviceModel references undefined DeviceType")
            if model.point_table_id not in self.point_tables:
                raise ValueError("DeviceModel references undefined PointTable")
        for device in self.site.devices.values():
            if device.device_model_id not in self.device_models:
                raise ValueError("Device references undefined DeviceModel")
            if any(group not in self.device_groups for group in device.device_group_ids):
                raise ValueError("Device references undefined DeviceGroup")
        for table_id, table in self.point_tables.items():
            if table_id != table.point_table_id:
                raise ValueError("PointTable index identity mismatch")
            for point in table.points.values():
                business = self.business_points.get(point.business_point_id)
                if business is None:
                    raise ValueError("Point references undefined BusinessPoint")
                canonical_source = self.units.units.get(point.source_unit.unit_id)
                canonical_standard = self.units.units.get(business.standard_unit.unit_id)
                if (
                    canonical_source != point.source_unit
                    or canonical_standard != business.standard_unit
                ):
                    raise ValueError("Point references undefined or conflicting Unit")
                if point.source_unit.quantity != business.standard_unit.quantity:
                    raise ValueError("Point and BusinessPoint have incompatible quantities")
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
