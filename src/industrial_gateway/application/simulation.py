"""Commander-authorized simulation execution with bounded in-process deduplication."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from contracts.execution_identity import expected_execution
from industrial_gateway.application.ports.simulation import (
    ExecutionJournal,
    SimulationInputPort,
    SubmissionUnknownError,
)
from industrial_gateway.application.variable_store import Scalar

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SimulationCommand:
    caller: str
    gateway_id: str
    device_id: str
    point_id: str
    value: Scalar
    request_id: str
    expected_revision: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class SimulationOutcome:
    request_id: str
    accepted: bool
    execution_id: str
    state: str
    error_code: str = ""
    message: str = ""
    effective_step: int = 0
    generation_id: str = ""


class SimulationController:
    """Keep active request identity stable even when a gRPC caller disconnects."""

    def __init__(
        self,
        input_factory: Callable[[str], SimulationInputPort],
        *,
        capacity: int = 16384,
        journal: ExecutionJournal | None = None,
    ) -> None:
        self._input_factory = input_factory
        self._capacity = capacity
        self._journal = journal
        self._requests: dict[
            tuple[str, str, str], tuple[SimulationCommand, str, asyncio.Task[SimulationOutcome]]
        ] = {}
        self._mutex = asyncio.Lock()
        self._target_locks: dict[tuple[str, str], asyncio.Lock] = {}

    @staticmethod
    def _digest(command: SimulationCommand) -> str:
        value = command.value
        fields = [
            command.device_id,
            command.point_id,
            type(value).__name__,
            value.hex() if isinstance(value, bytes) else value,
            command.expected_revision,
            command.expires_at.astimezone(UTC).isoformat(),
        ]
        return hashlib.sha256(json.dumps(fields, allow_nan=False).encode()).hexdigest()

    async def _stored(
        self, key: tuple[str, str, str], command: SimulationCommand | None = None
    ) -> SimulationOutcome | None:
        if self._journal is None:
            return None
        row = await asyncio.to_thread(self._journal.lookup, key)
        if row is None:
            return None
        digest, execution, generation = row
        expected = expected_execution(key[2], key[1])
        if expected and (execution != expected or not generation.strip()):
            return SimulationOutcome(key[2], False, "", "UNKNOWN", "EXECUTION_BINDING_MISMATCH")
        if command is not None and self._digest(command) != digest:
            return SimulationOutcome(key[2], False, "", "REJECTED", "IDEMPOTENCY_CONFLICT")
        return SimulationOutcome(
            key[2], True, execution, "UNKNOWN", "SUBMISSION_UNKNOWN", generation_id=generation
        )

    async def replay(self, command: SimulationCommand) -> SimulationOutcome | None:
        """Return an existing immutable request result without revalidating live state."""
        key = (command.caller, command.gateway_id, command.request_id)
        # SQLite 查找可能等待其他请求刷盘，不能在全局互斥区内等待磁盘。
        stored = None if key in self._requests else await self._stored(key, command)
        async with self._mutex:
            existing = self._requests.get(key)
            if existing is None:
                return stored
            original, _execution_id, task = existing
            if original != command:
                return SimulationOutcome(
                    request_id=command.request_id,
                    accepted=False,
                    execution_id="",
                    state="REJECTED",
                    error_code="IDEMPOTENCY_CONFLICT",
                )
        return await asyncio.shield(task)

    async def execute(self, command: SimulationCommand) -> SimulationOutcome:
        key = (command.caller, command.gateway_id, command.request_id)
        self._prune_expired()
        stored = None if key in self._requests else await self._stored(key, command)
        async with self._mutex:
            # 查库期间同一请求可能已经注册，优先复用其唯一任务。
            previous = self._requests.get(key)
            if previous is not None:
                original, execution_id, task = previous
                if original != command:
                    return SimulationOutcome(
                        request_id=command.request_id,
                        accepted=False,
                        execution_id="",
                        state="REJECTED",
                        error_code="IDEMPOTENCY_CONFLICT",
                    )
            else:
                if stored is not None:
                    return stored
                if len(self._requests) >= self._capacity:
                    return SimulationOutcome(
                        request_id=command.request_id,
                        accepted=False,
                        execution_id="",
                        state="REJECTED",
                        error_code="EXECUTION_CAPACITY_EXCEEDED",
                    )
                target = (command.gateway_id, command.device_id)
                lock = self._target_locks.setdefault(target, asyncio.Lock())
                execution_id = (
                    expected_execution(command.request_id, command.gateway_id) or uuid4().hex
                )
                task = asyncio.create_task(self._apply(command, execution_id, lock))
                self._requests[key] = (command, execution_id, task)
        # RPC 取消只结束客户端等待。原提交收束前不能让调用方释放实例和配置保护。
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            while not task.done():
                try:
                    await asyncio.wait({task})
                except asyncio.CancelledError:
                    continue
            raise

    async def result(self, *, caller: str, gateway_id: str, request_id: str) -> SimulationOutcome:
        key = (caller, gateway_id, request_id)
        async with self._mutex:
            existing = self._requests.get(key)
        if existing is None:
            stored = await self._stored(key)
            if stored is not None:
                return await self._query(gateway_id, stored)
            return SimulationOutcome(
                request_id=request_id,
                accepted=False,
                execution_id="",
                state="UNKNOWN",
                error_code="EXECUTION_NOT_OBSERVED",
            )
        execution_id, task = existing[1], existing[2]
        if not task.done():
            return SimulationOutcome(
                request_id=request_id,
                accepted=True,
                execution_id=execution_id,
                state="PENDING",
            )
        if task.cancelled():
            return SimulationOutcome(request_id, True, "", "UNKNOWN", "EXECUTION_CANCELLED")
        try:
            outcome = task.result()
        except Exception as exc:
            return SimulationOutcome(request_id, True, execution_id, "UNKNOWN", type(exc).__name__)
        if outcome.state not in {"ACCEPTED", "UNKNOWN"} or not outcome.generation_id:
            return outcome
        return await self._query(gateway_id, outcome)

    async def _query(self, gateway_id: str, outcome: SimulationOutcome) -> SimulationOutcome:
        request_id = outcome.request_id
        client: SimulationInputPort | None = None
        try:
            client = self._input_factory(gateway_id)
            client.start()
            state = await client.get_execution(
                generation_id=outcome.generation_id,
                request_id=request_id,
                timeout=2.0,
            )
            if state == "EXPIRED":
                return replace(outcome, accepted=False, state="REJECTED", error_code="EXPIRED")
            return replace(
                outcome,
                state=state,
                error_code="EXECUTION_NOT_CONFIRMED" if state == "UNKNOWN" else "",
            )
        except Exception as exc:
            logger.warning("simulation execution query failed: %s", type(exc).__name__)
            return replace(outcome, state="UNKNOWN", error_code="EXECUTION_QUERY_FAILED")
        finally:
            if client is not None:
                try:
                    await client.close()
                except Exception:
                    logger.exception("simulation query channel could not close")

    def _prune_expired(self) -> None:
        """Retire only expired settled identities after the bounded replay window."""
        threshold = datetime.now(UTC) - timedelta(minutes=10)
        expired = [
            key
            for key, (command, _execution_id, task) in self._requests.items()
            if task.done() and command.expires_at < threshold
        ]
        for key in expired:
            del self._requests[key]

    async def _apply(
        self, command: SimulationCommand, execution_id: str, lock: asyncio.Lock
    ) -> SimulationOutcome:
        async with lock:
            remaining = (command.expires_at - datetime.now(UTC)).total_seconds()
            if remaining <= 0:
                return SimulationOutcome(
                    command.request_id, False, execution_id, "REJECTED", "EXPIRED"
                )
            client: SimulationInputPort | None = None
            try:
                client = self._input_factory(command.gateway_id)
                client.start()

                async def reserve(generation_id: str) -> None:
                    # 必须在写入模型前落盘。竞争失败和存储异常均禁止下发。
                    if self._journal is not None:
                        await asyncio.to_thread(
                            self._journal.reserve,
                            (command.caller, command.gateway_id, command.request_id),
                            self._digest(command),
                            execution_id,
                            generation_id,
                        )

                receipt = await client.submit(
                    before_submit=reserve if self._journal is not None else None,
                    device_id=command.device_id,
                    point_id=command.point_id,
                    value=command.value,
                    request_id=command.request_id,
                    timeout=remaining,
                    expires_ns=(
                        command.expires_at.astimezone(UTC) - datetime(1970, 1, 1, tzinfo=UTC)
                    )
                    // timedelta(microseconds=1)
                    * 1000,
                )
                if not receipt.accepted:
                    return SimulationOutcome(
                        command.request_id,
                        False,
                        execution_id,
                        "REJECTED",
                        receipt.error_code,
                        receipt.message,
                    )
                if receipt.effective_step <= 0:
                    logger.warning(
                        "simulation submit for %s returned no effective step: %s",
                        command.request_id,
                        receipt,
                    )
                    return SimulationOutcome(
                        command.request_id,
                        True,
                        execution_id,
                        "UNKNOWN",
                        "NO_EFFECTIVE_STEP",
                        generation_id=receipt.generation_id,
                    )
                return SimulationOutcome(
                    command.request_id,
                    True,
                    execution_id,
                    "ACCEPTED",
                    effective_step=receipt.effective_step,
                    generation_id=receipt.generation_id,
                )
            except SubmissionUnknownError as exc:
                logger.warning(
                    "Generator receipt missing gateway=%s device=%s request=%s",
                    command.gateway_id,
                    command.device_id,
                    command.request_id,
                )
                return SimulationOutcome(
                    command.request_id,
                    True,
                    execution_id,
                    "UNKNOWN",
                    "SUBMISSION_UNKNOWN",
                    generation_id=exc.generation_id,
                )
            except (ValueError, PermissionError) as exc:
                return SimulationOutcome(
                    command.request_id,
                    False,
                    execution_id,
                    "REJECTED",
                    type(exc).__name__,
                )
            except Exception as exc:
                # The transport may have delivered the input before failing.
                logger.warning(
                    "simulation submit failed for %s: %s",
                    command.request_id,
                    type(exc).__name__,
                )
                return SimulationOutcome(
                    command.request_id,
                    True,
                    execution_id,
                    "UNKNOWN",
                    type(exc).__name__,
                )
            finally:
                if client is not None:
                    try:
                        await client.close()
                    except Exception:
                        logger.exception("simulation input channel could not close")
