"""Shared helpers for real-client protocol server interop tests."""

from __future__ import annotations

import socket
from dataclasses import dataclass, field
from typing import Any

from industrial_gateway.application.variable_store import Scalar


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@dataclass
class WriteCapture:
    """Record protocol writes reaching the gateway; optionally fail capture."""

    events: list[tuple[str, Scalar]] = field(default_factory=list)
    fail: bool = False

    async def __call__(self, variable_id: str, value: Scalar) -> None:
        if self.fail:
            raise RuntimeError("control capture rejected")
        self.events.append((variable_id, value))


@dataclass(frozen=True, slots=True)
class StubVariable:
    """Duck-typed variable descriptor matching ResolvedVariable shape."""

    data_type: str
    address: dict[str, Any]
    scale: float = 1.0
    offset: float = 0.0
