"""Application-side command binding and durable request identity."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CommandBinding:
    device_id: str
    channel: str
    point_id: str
    expected_revision: str
    unit: str

    def __post_init__(self) -> None:
        if (
            not self.device_id
            or self.channel not in {"p", "q"}
            or not self.point_id
            or not self.expected_revision
            or self.unit not in {"kW", "kvar"}
        ):
            raise ValueError("unverified Commander command binding")


@dataclass(frozen=True, slots=True)
class TrackedRequest:
    request_id: str
    cycle_ids: tuple[str, ...]
    command_devices: tuple[str, ...]
    accepted: bool
    progress: str
    io_settled: bool
    point_ids: tuple[str, ...]
    command_ids: tuple[str, ...]
