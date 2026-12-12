"""Authoritative runtime configuration retrieval port."""

from __future__ import annotations

from typing import Protocol, TypeVar

ConfigT_co = TypeVar("ConfigT_co", covariant=True)


class RuntimeConfigurationPort(Protocol[ConfigT_co]):
    """Retrieve the authoritative typed runtime configuration."""

    async def __call__(self) -> ConfigT_co: ...
