"""Nonblocking control observation publishing port."""

from __future__ import annotations

from typing import Protocol, TypeVar

PayloadT_contra = TypeVar("PayloadT_contra", contravariant=True)


class ControlStreamPort(Protocol[PayloadT_contra]):
    """Nonblocking publication; subscribers cannot trigger control calculations."""

    def has_subscribers(self, topic: str) -> bool: ...

    async def publish(self, topic: str, message: PayloadT_contra, config_hash: str) -> None: ...
