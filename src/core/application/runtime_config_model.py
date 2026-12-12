"""Transport-neutral metadata for an effective Configuration snapshot."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

ConfigT = TypeVar("ConfigT")


@dataclass(frozen=True, slots=True)
class ConfigSource(Generic[ConfigT]):
    """Carry only the last applied global Hash and typed configuration."""

    config_hash: str
    config: ConfigT
