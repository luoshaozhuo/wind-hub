"""Command submission and uncertain-result tracking port."""

from __future__ import annotations

from typing import Protocol, TypeVar

from energy_manager.application.dto.commander import CommandBinding, TrackedRequest
from energy_manager.application.services.joint_candidate import JointCandidate, JointSetpoint

ResultT_co = TypeVar("ResultT_co", covariant=True)


class CommanderPort(Protocol[ResultT_co]):
    """Fenced command submission and durable ambiguous-result tracking."""

    async def open(self) -> None: ...

    async def close(self) -> None: ...

    async def health(self) -> bool: ...

    async def verify(self, bindings: tuple[CommandBinding, ...]) -> None: ...

    async def submit(
        self,
        joint: JointCandidate,
        bindings: tuple[CommandBinding, ...],
        *,
        now_utc: float,
        request_id: str | None = None,
    ) -> TrackedRequest: ...

    async def poll_unresolved(
        self,
    ) -> tuple[tuple[TrackedRequest, ResultT_co], ...]: ...

    @property
    def pending_setpoints(self) -> tuple[tuple[JointSetpoint, ...], ...]: ...

    @property
    def isolated_devices(self) -> frozenset[str] | None:
        """None 表示无法安全划分未决范围，禁止全场新写入。"""
        ...

    @property
    def unresolved(self) -> frozenset[str]: ...
