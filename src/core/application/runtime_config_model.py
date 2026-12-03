"""Transport-neutral metadata for an effective Configuration snapshot."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

ConfigT = TypeVar("ConfigT")


@dataclass(frozen=True, slots=True)
class ConfigSource(Generic[ConfigT]):
    """Keep revision/hash metadata independent of the infrastructure RPC client."""

    revision: int
    config_hash: str
    config: ConfigT
