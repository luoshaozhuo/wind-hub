"""Application-owned interfaces for external data, commands and observability.

Type parameters keep transport and Protobuf types inside adapters.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, TypeVar

from energy_manager.application.dto.commander import CommandBinding, TrackedRequest
from energy_manager.application.services.joint_candidate import JointCandidate
from energy_manager.domain.value_objects.device import Sample

ConfigT_co = TypeVar("ConfigT_co", covariant=True)
BindingT_contra = TypeVar("BindingT_contra", contravariant=True)
PayloadT_contra = TypeVar("PayloadT_contra", contravariant=True)
ResultT_co = TypeVar("ResultT_co", covariant=True)


class RuntimeConfigurationPort(Protocol[ConfigT_co]):
    """Retrieve the authoritative typed runtime configuration."""

    async def __call__(self) -> ConfigT_co: ...


class DeviceStateInputPort(Protocol[BindingT_contra]):
    """Read only explicitly configured point identities."""

    async def ping(self) -> None: ...

    async def read(
        self, bindings: tuple[BindingT_contra, ...]
    ) -> dict[tuple[str, str], Sample]: ...


class CommanderPort(Protocol[ResultT_co]):
    """Fenced command submission and durable ambiguous-result tracking."""

    async def open(self) -> None: ...

    async def close(self) -> None: ...

    async def health(self) -> bool: ...

    async def verify(self, bindings: tuple[CommandBinding, ...]) -> None: ...

    async def submit(
        self, joint: JointCandidate, bindings: tuple[CommandBinding, ...],
        *, now_utc: float, request_id: str | None = None
    ) -> TrackedRequest: ...

    async def poll_unresolved(
        self,
    ) -> tuple[tuple[TrackedRequest, ResultT_co], ...]: ...

    @property
    def unresolved(self) -> frozenset[str]: ...


class ControlStreamPort(Protocol[PayloadT_contra]):
    """Nonblocking publication; subscribers cannot trigger control calculations."""

    async def publish(
        self, topic: str, message: PayloadT_contra, config_hash: str
    ) -> None: ...
