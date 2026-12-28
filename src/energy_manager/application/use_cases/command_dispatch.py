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
        wake: asyncio.Event | None = None,
    ) -> None:
        self._wake = wake
        self._engine = engine
        self._commander = commander
        self._bindings = bindings
        self._send_lock = asyncio.Lock()
        self._poll: asyncio.Task[tuple[tuple[TrackedRequest, ResultT], ...]] | None = None
        self._submission: asyncio.Task[TrackedRequest] | None = None
        self._submission_hash = ""
        self._deferred_query = False

        self.reason = ""
        self._submitted: dict[tuple[str, str | None, str | None], float] = {}

    def _notify(self, _task: object) -> None:
        if self._wake is not None:
            self._wake.set()

    @property
    def unresolved(self) -> frozenset[str]:
        return self._commander.unresolved

    async def verify(self) -> None:
        await self._commander.verify(self._bindings)

    @property
    def submitted_count(self) -> int:
        return len(self._submitted)

    @property
    def busy(self) -> bool:
        return self._submission is not None or self._poll is not None

    async def drain(
        self,
    ) -> tuple[DispatchReceipt | None, tuple[tuple[TrackedRequest, ResultT], ...]]:
        """返回停机收束的接纳与查询结果，供运行器按原身份发布。"""
        if self._poll is not None:
            await asyncio.shield(self._poll)
        if self._submission is not None:
            await asyncio.shield(self._submission)
        return self.collect_submission(), self._collect_query() if self._poll is not None else ()

    def collect_submission(self) -> DispatchReceipt | None:
        task = self._submission
        if task is None or not task.done():
            return None
        self._submission = None
        if self._deferred_query and self._wake is not None:
            self._wake.set()
        request = task.result()
        self.reason = "SUBMITTED" if request.accepted else "REJECTED"
        return DispatchReceipt(request=request, config_hash=self._submission_hash)

    def replace_bindings(self, bindings: tuple[CommandBinding, ...]) -> None:
        """Call only from the runner's serialized configuration boundary."""
        if self.busy or self._commander.unresolved:
            raise RuntimeError("unresolved Commander requests block configuration replacement")
        self._bindings = bindings
        self._submitted.clear()

    def _blocked(self) -> bool:
        # 已经明确隔离的设备在联合分配中排除，慢查询不再占用其他设备的发送槽。
        return self._submission is not None or bool(
            (self._poll is not None or self._commander.unresolved)
            and not self._commander.isolated_devices
        )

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
            self._submission_hash = joint.config_hash
            self._submission = asyncio.create_task(
                self._commander.submit(joint, self._bindings, now_utc=now_utc)
            )
            self._submission.add_done_callback(self._notify)
            await asyncio.sleep(0)
            return self.collect_submission()

    def _collect_query(self) -> tuple[tuple[TrackedRequest, ResultT], ...]:
        task = self._poll
        if task is None or not task.done():
            return ()
        self._poll = None
        records = task.result()
        isolated = self._commander.isolated_devices if self._commander.unresolved else frozenset()
        if isolated is not None:
            self._engine.isolate_devices(isolated)
        if any(item.io_settled and item.progress == "UNKNOWN" for item, _ in records):
            self._engine.require_new_cycle()
        return records

    async def query_due(
        self, *, now_monotonic: float
    ) -> tuple[tuple[TrackedRequest, ResultT], ...]:
        # 结果只在周期边界应用。回执未归档前不查询，不允许新查询覆盖迟到结果。
        due = self._engine.tick_query(now_monotonic=now_monotonic, busy=self.busy)
        if self._poll is not None:
            return self._collect_query()
        if self._submission is not None:
            return ()
        if not self._commander.unresolved:
            self._deferred_query = False
            return ()
        if due is not None or self._deferred_query:
            # 仅在已核实局部隔离时让本槽先服务健康设备。唤醒一次补查原请求，
            # 不把同相位的周期查询变成永久占用发送槽的任务。
            if (
                not self._deferred_query
                and self._wake is not None
                and self._commander.isolated_devices
                and self._engine.send_due(now_monotonic)
            ):
                self._deferred_query = True
                self._wake.set()
                return ()
            self._deferred_query = False
            self._poll = asyncio.create_task(self._commander.poll_unresolved())
            self._poll.add_done_callback(self._notify)
            await asyncio.sleep(0)
        return self._collect_query()
