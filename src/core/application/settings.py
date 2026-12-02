"""Shared runtime value types retained by the active ADS and logging adapters."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


def _nonempty(value: str, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must not be empty")


@dataclass(frozen=True, slots=True)
class ADSLocalConfig:
    """Local AMS router identity for the ADS driver, not a YAML document."""

    local_ams_net_id: str
    local_ip: str
    request_timeout_ms: int = 1000
    connect_timeout_ms: int = 3000
    close_timeout_ms: int = 3000

    def __post_init__(self) -> None:
        _nonempty(self.local_ams_net_id, "local_ams_net_id")
        _nonempty(self.local_ip, "local_ip")
        for name in ("request_timeout_ms", "connect_timeout_ms", "close_timeout_ms"):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True, slots=True)
class LogSettings:
    """Validated process logging policy, independent of Configuration transport."""

    level: str = "INFO"
    path: str = "/var/tmp/wind-hub/logs"
    console: bool = True
    max_size_mb: float = 100.0
    retention_days: int = 30

    def __post_init__(self) -> None:
        if self.level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("logs.level must be a standard uppercase logging level")
        _nonempty(self.path, "logs.path")
        if type(self.console) is not bool:
            raise ValueError("logs.console must be boolean")
        if (
            type(self.max_size_mb) not in (int, float)
            or not isfinite(self.max_size_mb)
            or self.max_size_mb <= 0
        ):
            raise ValueError("logs.max_size_mb must be a positive finite number")
        if type(self.retention_days) is not int or self.retention_days < 1:
            raise ValueError("logs.retention_days must be a positive integer")
