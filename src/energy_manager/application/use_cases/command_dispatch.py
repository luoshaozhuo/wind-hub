"""Coordinate Commander submission and result polling through an application Port.

A claimed send slot is never resubmitted after an ambiguous transport outcome.
The Commander adapter alone owns the durable request journal.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextvars import Context
from dataclasses import dataclass
from typing import Generic, TypeVar

from energy_manager.application.dto.commander import (
    CommandBinding,
    SubmissionTrace,
    TrackedRequest,
    submission_trace,
)
from energy_manager.application.ports.commander import CommanderPort
from energy_manager.application.services.control_engine import ControlEngine

ResultT = TypeVar("ResultT")


class _Stage[T]:
    """常驻单槽。未决 RPC 脱离时原执行器只结算该 RPC，不承接下一槽。"""

    def __init__(self, name: str) -> None:
        self.name = name
        self.ready = asyncio.Event()
        self.task: asyncio.Task[None] | None = None
        self.job: (
            tuple[Callable[[], Awaitable[T]], asyncio.Future[T], SubmissionTrace | None] | None
        ) = None
        self.retired = False

    def submit(self, call: Callable[[], Awaitable[T]]) -> asyncio.Future[T]:
        if self.job or self.retired:
            raise RuntimeError("控制执行槽未释放")
        result: asyncio.Future[T] = asyncio.get_running_loop().create_future()
        self.job = (call, result, submission_trace.get())
        self.ready.set()
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._run(), name=self.name, context=Context())
        return result

    async def _run(self) -> None:
        while not self.retired or self.job:
            await self.ready.wait()
            self.ready.clear()
            if self.job is None:
                return
            call, result, trace = self.job
            token = submission_trace.set(trace)
            try:
                if not result.cancelled():
                    value = await call()
                    if not result.done():
                        result.set_result(value)
                    del value
            except asyncio.CancelledError:
                result.cancel()
                raise
            except Exception as exc:
                if not result.done():
                    result.set_exception(exc)
            finally:
                self.job = None
                submission_trace.reset(token)
                del call, result, trace, token

    def retire(self) -> None:
        self.retired = True
        self.ready.set()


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
        self._closing: set[asyncio.Task[None]] = set()
        self._send_stage = _Stage[TrackedRequest]("em-submit")
        self._query_stage = _Stage[tuple[tuple[TrackedRequest, ResultT], ...]]("em-query")
        self._poll: asyncio.Future[tuple[tuple[TrackedRequest, ResultT], ...]] | None = None
        self._submission: asyncio.Future[TrackedRequest] | None = None
        self._submission_hash = ""

        self.reason = ""
        self._submitted = 0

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
        return self._submitted

    @property
    def busy(self) -> bool:
        return self._submission is not None or self._poll is not None or bool(self._closing)

    async def drain(
        self,
    ) -> tuple[DispatchReceipt | None, tuple[tuple[TrackedRequest, ResultT], ...]]:
        """返回停机收束的接纳与查询结果，供运行器按原身份发布。"""
        if self._closing:
            closing = tuple(self._closing)
            await asyncio.gather(*closing, return_exceptions=True)
            self._closing.difference_update(closing)
        if self._poll is not None:
            await asyncio.shield(self._poll)
        if self._submission is not None:
            await asyncio.shield(self._submission)
        stages = self._send_stage, self._query_stage
        for stage in stages:
            stage.retire()
        await asyncio.gather(
            *(stage.task for stage in stages if stage.task is not None), return_exceptions=True
        )
        self._send_stage = _Stage("em-submit")
        self._query_stage = _Stage("em-query")
        return self.collect_submission(), self._collect_query() if self._poll is not None else ()

    def discard_expired(self, trace: SubmissionTrace, now: float) -> bool:
        """撤销上一槽尚未交付的准备。已发 RPC 必须收回回执。"""
        task = self._submission
        if task is None or task.done() or trace.rpc_started or now < trace.deadline:
            return False
        self._submission = None
        worker = self._send_stage.task
        assert worker is not None
        self._send_stage.retire()
        self._send_stage = _Stage("em-submit")
        self._closing.add(worker)
        worker.add_done_callback(self._closed)
        worker.cancel()
        return True

    def _closed(self, task: asyncio.Task[None]) -> None:
        self._closing.discard(task)
        if not task.cancelled():
            task.result()

    def detach_cycle(self) -> asyncio.Future[TrackedRequest]:
        """已发出的周期 RPC 由原槽继续收取，释放下一槽入口。"""
        task = self._submission
        if task is None:
            raise RuntimeError("no submission in flight")
        worker = self._send_stage.task
        assert worker is not None
        self._closing.add(worker)
        worker.add_done_callback(self._closed)
        self._send_stage.retire()
        self._send_stage = _Stage("em-submit")
        self._submission = None
        return task

    def collect_submission(self) -> DispatchReceipt | None:
        task = self._submission
        if task is None or not task.done():
            return None
        self._submission = None
        request = task.result()
        self.reason = "SUBMITTED" if request.accepted else "REJECTED"
        return DispatchReceipt(request=request, config_hash=self._submission_hash)

    def replace_bindings(self, bindings: tuple[CommandBinding, ...]) -> None:
        """Call only from the runner's serialized configuration boundary."""
        if self.busy or self._commander.unresolved:
            raise RuntimeError("unresolved Commander requests block configuration replacement")
        self._bindings = bindings
        self._submitted = 0

    def _blocked(self) -> bool:
        return self._submission is not None or (
            bool(self._commander.unresolved) and self._commander.isolated_devices is None
        )

    async def submit_due(
        self, *, now_utc: float, now_monotonic: float, defer_collection: bool = False
    ) -> DispatchReceipt | None:
        self.reason = ""
        if not self._engine.send_due(now_monotonic):
            return None
        if self._blocked():
            self.reason = "IN_FLIGHT"
            self._engine.tick_send(now_monotonic=now_monotonic, now_utc=now_utc, busy=True)
            return None
        decision = self._engine.tick_send(now_monotonic=now_monotonic, now_utc=now_utc)
        if decision is None or decision.joint is None or not decision.joint.setpoints:
            self.reason = "NO_VALID_CANDIDATE"
            return None
        trace = submission_trace.get()
        if trace is not None:
            trace.deadline = decision.deadline
        joint = decision.joint
        # 控制槽已被唯一认领，无需保留历史候选键。
        self._submitted += 1
        self.reason = "SUBMISSION_UNCONFIRMED"
        self._submission_hash = joint.config_hash
        bindings = self._bindings
        self._submission = self._send_stage.submit(
            lambda: self._commander.submit(joint, bindings, now_utc=now_utc)
        )
        self._submission.add_done_callback(self._notify)
        await asyncio.sleep(0)
        return None if defer_collection else self.collect_submission()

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
        due = self._engine.tick_query(
            now_monotonic=now_monotonic, busy=self._poll is not None and not self._poll.done()
        )
        completed = self._collect_query()
        if due is not None and self._poll is None and self._commander.unresolved:
            self._poll = self._query_stage.submit(self._commander.poll_unresolved)
            self._poll.add_done_callback(self._notify)
            if not completed:
                await asyncio.sleep(0)
        return completed or self._collect_query()
