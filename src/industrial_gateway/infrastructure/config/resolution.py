"""Resolved Gateway listener/variable plans from the current SQLite DTO only."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.config.schema import ServerConfig


@dataclass(frozen=True, slots=True)
class ResolvedVariable:
    variable_id: str
    data_type: str
    address: Mapping[str, Any]
    scale: float = 1.0
    offset: float = 0.0


@dataclass(frozen=True, slots=True)
class ResolvedServer:
    settings: ServerConfig
    protocol: str
    variables: Mapping[str, ResolvedVariable]
    registers: tuple[RegisterMapping, ...]
    unit_id: int | None
    ams_net_id: str | None = None
    ams_port: int | None = None


@dataclass(frozen=True, slots=True)
class ResolvedGateway:
    service: Any
    servers: Mapping[str, ResolvedServer]
    revision: str
