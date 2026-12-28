"""Coordinate Commander submission and result polling through an application Port.

A claimed send slot is never resubmitted after an ambiguous transport outcome.
The Commander adapter alone owns the durable request journal.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Generic, TypeVar

from energy_manager.application.dto.commander import CommandBinding, TrackedRequest
from energy_manager.application.ports.commander import CommanderPort
from energy_manager.application.services.control_engine import ControlEngine

ResultT = TypeVar("ResultT")


@dataclass(frozen=True, slots=True)
class DispatchReceipt:
    request: TrackedRequest
    config_hash: str


class CommandDispatchUseCase(Generic[ResultT]):
    """Enforce one submission per control candidate and quarantine UNKNOWN."""

    def __init__(
        self,
        engine: ControlEngine,
        commander: CommanderPort[ResultT],
        bindings: tuple[CommandBinding, ...],
    ) -> None:
        self._engine = engine
        self._commander = commander
        self._bindings = bindings
        self._send_lock = asyncio.Lock()
        self._query_lock = asyncio.Lock()
        self.reason = ""
        self._submitted: dict[tuple[str, str | None, str | None], float] = {}

    @property
    def unresolved(self) -> frozenset[str]:
        return self._commander.unresolved

    async def verify(self) -> None:
        await self._commander.verify(self._bindings)

    @property
    def submitted_count(self) -> int:
        return len(self._submitted)

    def replace_bindings(self, bindings: tuple[CommandBinding, ...]) -> None:
        """Call only from the runner's serialized configuration boundary."""
        if self._commander.unresolved:
            raise RuntimeError("unresolved Commander requests block configuration replacement")
        self._bindings = bindings
        self._submitted.clear()

    def _blocked(self) -> bool:
        return bool(self._commander.unresolved and not self._commander.isolated_devices)

    async def submit_due(self, *, now_utc: float, now_monotonic: float) -> DispatchReceipt | None:
        self.reason = ""
        if not self._engine.send_due(now_monotonic):
            return None
        if self._send_lock.locked() or self._blocked():
            self.reason = "IN_FLIGHT"
            self._engine.tick_send(now_monotonic=now_monotonic, now_utc=now_utc, busy=True)
            return None
        async with self._send_lock:
            if self._blocked():
                return None
            decision = self._engine.tick_send(now_monotonic=now_monotonic, now_utc=now_utc)
            if decision is None or decision.joint is None or not decision.joint.setpoints:
                self.reason = "NO_VALID_CANDIDATE"
                return None
            joint = decision.joint
            key = (joint.config_hash, joint.p_cycle_id, joint.q_cycle_id)
            self._submitted = {
                recorded: deadline
                for recorded, deadline in self._submitted.items()
                if deadline > now_utc
            }
            if key in self._submitted:
                self.reason = "DUPLICATE"
                return None
            # Reserve before network I/O; UNKNOWN is never eligible for blind retry.
            self._submitted[key] = joint.expires_at
            self.reason = "SUBMISSION_UNCONFIRMED"
            request = await self._commander.submit(joint, self._bindings, now_utc=now_utc)
            self.reason = "SUBMITTED" if request.accepted else "REJECTED"
            return DispatchReceipt(request=request, config_hash=joint.config_hash)

    async def query_due(
        self, *, now_monotonic: float
    ) -> tuple[tuple[TrackedRequest, ResultT], ...]:
        if self._query_lock.locked():
            return ()
        async with self._query_lock:
            if self._engine.tick_query(now_monotonic=now_monotonic) is None:
                return ()
            records = await self._commander.poll_unresolved()
            isolated = (
                self._commander.isolated_devices if self._commander.unresolved else frozenset()
            )
            if isolated is not None:
                self._engine.isolate_devices(isolated)
            if any(item.io_settled and item.progress == "UNKNOWN" for item, _ in records):
                self._engine.require_new_cycle()
            return records
