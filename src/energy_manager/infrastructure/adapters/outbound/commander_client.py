"""Commander gRPC adapter with request-scoped tracking and fail-closed I/O ambiguity.

An accepted batch is not a physical execution success. Transport loss keeps the
same request_id and never triggers an implicit second SubmitCommands.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import sqlite3
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar, cast

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as cmd_grpc
from contracts import common_pb2 as common
from core.infrastructure.control_archive import ControlArchive
from energy_manager.application.dto.commander import (
    CommandBinding,
    TrackedRequest,
    submission_trace,
)
from energy_manager.application.services.joint_candidate import JointCandidate, JointSetpoint
from energy_manager.infrastructure.adapters.outbound.manual import ManualJournal, ManualRequest
from energy_manager.infrastructure.business_units import business_number, control_unit
from energy_manager.infrastructure.trials import TrialController

_Reply = TypeVar("_Reply")


async def _rpc_reply(call: _Reply) -> _Reply:
    """Bridge grpc.aio asynchronous invocation to generated synchronous stub typing."""
    return await cast(Awaitable[_Reply], call)


class CommanderAdapterError(ValueError):
    """Commander mapping or control preparation is incomplete."""


def _identities(raw: str) -> tuple[str, ...]:
    """日志只接受字符串数组，不能把 JSON 字符串或对象拆成身份序列。"""
    values = json.loads(raw)
    if not isinstance(values, list) or not all(isinstance(x, str) and x.strip() for x in values):
        raise CommanderAdapterError("invalid Commander journal identities")
    return tuple(values)


def _terminal_outcomes_match(result: cmd.GetRequestResultResponse) -> bool:
    """逐条核对终态和执行结果，再核对批次汇总。写入收敛与执行结果独立。"""
    expected = {
        "UNKNOWN": "UNKNOWN",
        "SUCCEEDED": "CONFIRMED_SUCCESS",
        "FAILED": "CONFIRMED_FAILURE",
        "INTERRUPTED": "NOT_SENT",
        "EXPIRED": "NOT_SENT",
        "CANCELLED": "NOT_SENT",
    }
    if not result.commands or any(
        expected.get(item.state) != item.outcome for item in result.commands
    ):
        return False
    outcomes = {item.outcome for item in result.commands}
    if "UNKNOWN" in outcomes:
        return result.state == "UNKNOWN"
    if outcomes == {"CONFIRMED_SUCCESS"}:
        return result.state == "SUCCEEDED"
    if outcomes == {"NOT_SENT"}:
        return result.state == "NOT_SENT"
    if "CONFIRMED_SUCCESS" in outcomes:
        return result.state == "PARTIAL"
    return result.state == "FAILED"


def _is_settled(result: cmd.GetRequestResultResponse) -> bool:
    return (
        result.io_settled
        and all(c.io_settled for c in result.commands)
        and _terminal_outcomes_match(result)
    )


@dataclass(frozen=True, slots=True)
class _CommandPlan:
    bindings: tuple[CommandBinding, ...]
    points: dict[tuple[str, str], tuple[CommandBinding, str, cmd.CommandItem]]


class CommanderClient:
    """A single gRPC client session; all submissions explicitly fenced by revision."""

    def __init__(
        self,
        endpoint: str,
        *,
        token: str,
        timeout_s: float,
        journal_path: Path | None = None,
    ) -> None:
        if not endpoint or not token or not math.isfinite(timeout_s) or timeout_s <= 0:
            raise CommanderAdapterError("Commander connection requires endpoint, token and timeout")
        self.trials: TrialController | None = None
        self.archive: ControlArchive | None = None
        self.validate_submission: Callable[[JointCandidate, float], None] | None = None
        self._endpoint = endpoint
        self._metadata = (("authorization", f"Bearer {token}"),)
        self._timeout = timeout_s
        self._channel: grpc.aio.Channel | None = None
        self._plan: _CommandPlan | None = None
        self._prepared: _CommandPlan | None = None
        self._stub: cmd_grpc.CommanderServiceStub | None = None
        self._tracked: dict[str, TrackedRequest] = {}
        self._unresolved: set[str] = set()
        self._automatic: dict[str, tuple[JointSetpoint, ...]] = {}
        self._isolations: dict[str, frozenset[str]] = {}
        self._journal_path = journal_path
        self._journal: sqlite3.Connection | None = None
        self._lock = asyncio.Lock()
        self._sending: set[str] = set()
        self._ordinary_sending: dict[str, asyncio.Event] = {}
        self._manual: ManualJournal | None = None

    @property
    def manual(self) -> ManualJournal:
        if self._manual is None:
            raise CommanderAdapterError("manual journal unavailable")
        return self._manual

    def _persist(self, tracked: TrackedRequest, *, new: bool = False) -> None:
        journal = self._journal
        if journal is None:
            raise CommanderAdapterError("durable Commander request journal is unavailable")
        try:
            if new:
                journal.execute(
                    "INSERT INTO pending(request_id,cycle_ids,command_devices,accepted,progress,"
                    "point_ids,command_ids,dispatch_config_hash,trial_id,round_index)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (
                        tracked.request_id,
                        json.dumps(tracked.cycle_ids),
                        json.dumps(tracked.command_devices),
                        int(tracked.accepted),
                        tracked.progress,
                        json.dumps(tracked.point_ids),
                        json.dumps(tracked.command_ids),
                        tracked.dispatch_config_hash,
                        tracked.trial_id,
                        tracked.round_index,
                    ),
                )
            else:
                updated = journal.execute(
                    "UPDATE pending SET "
                    "accepted=?,progress=?,point_ids=?,command_ids=?,submitted_ns=? "
                    "WHERE request_id=?",
                    (
                        int(tracked.accepted),
                        tracked.progress,
                        json.dumps(tracked.point_ids),
                        json.dumps(tracked.command_ids),
                        tracked.submitted_ns,
                        tracked.request_id,
                    ),
                )
                if updated.rowcount != 1:
                    raise CommanderAdapterError("missing pending Commander request")
        except sqlite3.Error as exc:
            raise CommanderAdapterError("cannot durably journal Commander request") from exc

    def _settle(self, request_id: str, status: str | None = None) -> None:
        if self._journal is None:
            raise CommanderAdapterError("durable journal is unavailable")
        try:
            self._journal.execute("BEGIN IMMEDIATE")
            if status:
                self.manual.finish(request_id, status)
            deleted = self._journal.execute("DELETE FROM pending WHERE request_id=?", (request_id,))
            if deleted.rowcount != 1:
                raise CommanderAdapterError("missing pending Commander request")
            self._journal.commit()
        except (ValueError, sqlite3.Error) as exc:
            self._journal.rollback()
            raise CommanderAdapterError("unable to settle durable Commander request") from exc

    async def open(self) -> None:
        if self._channel is not None:
            return
        if self._journal_path is None:
            raise CommanderAdapterError("persistent Commander request journal is required")
        journal = None
        restored: dict[str, TrackedRequest] = {}
        try:
            self._journal_path.parent.mkdir(parents=True, exist_ok=True)
            journal = sqlite3.connect(
                self._journal_path, isolation_level=None, timeout=2.0, check_same_thread=False
            )
            journal.row_factory = sqlite3.Row
            journal.execute("PRAGMA journal_mode=WAL")
            journal.execute("PRAGMA synchronous=FULL")
            journal.execute(
                "CREATE TABLE IF NOT EXISTS pending("
                "request_id TEXT PRIMARY KEY NOT NULL,"
                "cycle_ids TEXT NOT NULL,"
                "command_devices TEXT NOT NULL,"
                "accepted INTEGER NOT NULL,"
                "progress TEXT NOT NULL,point_ids TEXT,command_ids TEXT,dispatch_config_hash TEXT,"
                "submitted_ns INTEGER,trial_id TEXT,round_index INTEGER)"
            )
            columns = {r[1] for r in journal.execute("PRAGMA table_info(pending)")}
            if columns != {
                "request_id",
                "cycle_ids",
                "command_devices",
                "accepted",
                "progress",
                "point_ids",
                "command_ids",
                "dispatch_config_hash",
                "submitted_ns",
                "trial_id",
                "round_index",
            }:
                raise CommanderAdapterError("unsupported pending journal structure")
            self._manual = ManualJournal(journal)
            for row in journal.execute("SELECT * FROM pending"):
                ident = str(row["request_id"])
                if not ident or ident in restored:
                    raise CommanderAdapterError("corrupt Commander journal identity")
                cycles = _identities(row["cycle_ids"])
                dispatch_hash = row["dispatch_config_hash"]
                if dispatch_hash is not None and (
                    not isinstance(dispatch_hash, str) or not dispatch_hash.strip()
                ):
                    raise CommanderAdapterError("invalid dispatch configuration hash")
                devices = _identities(row["command_devices"])
                points = _identities(row["point_ids"]) if row["point_ids"] is not None else ()
                commands = _identities(row["command_ids"]) if row["command_ids"] is not None else ()
                if (
                    not devices
                    or row["accepted"] not in (0, 1)
                    or (commands and not points)
                    or (points and len(set(zip(devices, points, strict=False))) != len(devices))
                    or (row["point_ids"] is not None and len(points) != len(devices))
                    or (
                        commands
                        and (len(commands) != len(devices) or len(set(commands)) != len(commands))
                    )
                ):
                    raise CommanderAdapterError("corrupt Commander journal payload")
                restored[ident] = TrackedRequest(
                    request_id=ident,
                    cycle_ids=cycles,
                    dispatch_config_hash=dispatch_hash or "",
                    submitted_ns=row["submitted_ns"] or 0,
                    trial_id=row["trial_id"] or "",
                    round_index=row["round_index"] or 0,
                    command_devices=devices,
                    point_ids=points,
                    command_ids=commands,
                    accepted=bool(row["accepted"]),
                    progress=str(row["progress"]),
                    io_settled=False,
                )
        except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
            if journal is not None:
                journal.close()
            raise CommanderAdapterError("failed to restore durable Commander journal") from exc
        self._journal = journal
        self._tracked = restored
        self._unresolved = set(restored)
        self._automatic.clear()
        self._sending.clear()
        self._ordinary_sending.clear()
        self._isolations.clear()
        self._channel = grpc.aio.insecure_channel(self._endpoint)
        self._stub = cmd_grpc.CommanderServiceStub(self._channel)

    async def close(self) -> None:
        if self._channel is not None:
            await self._channel.close()
            self._channel = None
            self._plan = self._prepared = None
            self._stub = None
        if self._journal is not None:
            self._manual = None
            self._journal.close()
            self._journal = None

    async def health(self) -> bool:
        """Prove that the real Commander query endpoint is responding."""
        stub = self._stub
        if stub is None:
            return False
        reply = await _rpc_reply(
            stub.ListDevices(
                cmd.ListDevicesRequest(page_size=1),
                timeout=self._timeout,
                metadata=self._metadata,
            )
        )
        return reply is not None

    async def verify(self, bindings: tuple[CommandBinding, ...]) -> None:
        """Use Commander authoritative point metadata and current revision."""
        self._prepared = await self._prepare_plan(bindings)

    async def _prepare_plan(self, bindings: tuple[CommandBinding, ...]) -> _CommandPlan:
        if len({(b.device_id, b.channel) for b in bindings}) != len(bindings) or len(
            {(b.device_id, b.point_id) for b in bindings}
        ) != len(bindings):
            raise CommanderAdapterError("duplicate Commander point mapping")
        units = await self._verified_units(bindings)
        return _CommandPlan(
            bindings,
            {
                (b.device_id, b.channel): (
                    b,
                    units[b],
                    cmd.CommandItem(
                        device_id=b.device_id,
                        point_id=b.point_id,
                        expected_revision=b.expected_revision,
                    ),
                )
                for b in bindings
            },
        )

    async def _plan_for(self, bindings: tuple[CommandBinding, ...], manual: bool) -> _CommandPlan:
        # 新配置通过校验后才可按对应绑定启用，准备失败不覆盖运行中的计划。
        if self._prepared is not None and self._prepared.bindings == bindings:
            self._plan, self._prepared = self._prepared, None
        if self._plan is not None and self._plan.bindings == bindings:
            return self._plan
        plan = await self._prepare_plan(bindings)
        if not manual:
            self._plan = plan
        return plan

    async def _verified_units(
        self, bindings: tuple[CommandBinding, ...]
    ) -> dict[CommandBinding, str]:
        units: dict[CommandBinding, str] = {}
        stub = self._stub
        if stub is None:
            raise CommanderAdapterError("Commander is not connected")
        grouped: dict[str, list[CommandBinding]] = {}
        for binding in bindings:
            grouped.setdefault(binding.device_id, []).append(binding)

        async def verify_device(group: list[CommandBinding]) -> None:
            binding = group[0]
            device = await _rpc_reply(
                stub.GetDevice(
                    common.ObjectId(id=binding.device_id),
                    timeout=self._timeout,
                    metadata=self._metadata,
                )
            )
            if device.device.device_id != binding.device_id or device.device.availability not in (
                "CONFIGURED",
                "BLOCKED",
            ):
                raise CommanderAdapterError("Commander device identity or availability mismatch")
            if any(device.device.revision != item.expected_revision for item in group):
                raise CommanderAdapterError("Commander device revision differs from applied config")
            token = ""
            wanted = {item.point_id for item in group}
            found: dict[str, common.PointMetadata] = {}
            seen_tokens: set[str] = set()
            while True:
                points = await _rpc_reply(
                    stub.ListPoints(
                        cmd.ListPointsRequest(
                            device_id=binding.device_id,
                            page_size=500,
                            page_token=token,
                        ),
                        timeout=self._timeout,
                        metadata=self._metadata,
                    )
                )
                for entry in points.points:
                    if entry.point_id in wanted:
                        if entry.point_id in found:
                            raise CommanderAdapterError("duplicate Commander point identity")
                        found[entry.point_id] = entry
                next_token = points.next_page_token
                if not next_token:
                    break
                if next_token == token or next_token in seen_tokens:
                    raise CommanderAdapterError("Commander pagination made no progress")
                seen_tokens.add(next_token)
                token = next_token
            for binding in group:
                point = found.get(binding.point_id)
                if (
                    point is None
                    or not point.writable
                    or control_unit(point.unit) != binding.unit
                    or point.revision != binding.expected_revision
                ):
                    raise CommanderAdapterError(
                        "Commander point is not writable under expected revision"
                    )

                units[binding] = point.unit

        # 只读核验有界并行。失败或取消时收回本批所有读取，不进入控制提交。
        groups = list(grouped.values())
        for start in range(0, len(groups), 16):
            tasks = [
                asyncio.create_task(verify_device(group)) for group in groups[start : start + 16]
            ]
            try:
                await asyncio.gather(*tasks)
            finally:
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        if self._stub is not stub:
            raise CommanderAdapterError("Commander changed during configuration verification")
        return units

    @property
    def pending_setpoints(self) -> tuple[tuple[JointSetpoint, ...], ...]:
        return tuple(self._automatic.values())

    @property
    def isolated_devices(self) -> frozenset[str] | None:
        if not self._unresolved:
            return frozenset()
        if self.trials and self.trials.active:
            return None
        for key in self._unresolved:
            if key in self._isolations or key in self._sending:
                continue
            if key not in self._automatic or self._tracked[key].progress not in {
                "ACCEPTED",
                "EXECUTING",
            }:
                return None
        return frozenset(d for group in self._isolations.values() for d in group)

    def _check_scope(self, joint: JointCandidate, manual: ManualRequest | None) -> frozenset[str]:
        isolated = self.isolated_devices
        if (
            isolated is None
            or (manual is not None and self._unresolved)
            or any(item.device_id in isolated for item in joint.setpoints)
            or any(
                self._tracked[key].dispatch_config_hash != joint.config_hash
                for key in self._unresolved
            )
        ):
            raise CommanderAdapterError("unresolved Commander request")
        return isolated

    async def submit(
        self,
        joint: JointCandidate,
        bindings: tuple[CommandBinding, ...],
        *,
        now_utc: float,
        request_id: str | None = None,
        manual: ManualRequest | None = None,
        recheck: Callable[[], None] | None = None,
    ) -> TrackedRequest:
        """One call per prepared decision; timeouts remain quarantined as UNKNOWN."""
        stub = self._stub
        if stub is None:
            raise CommanderAdapterError("Commander is not connected")
        if (
            not math.isfinite(now_utc)
            or not math.isfinite(joint.expires_at)
            or now_utc >= joint.expires_at
        ):
            raise CommanderAdapterError("joint candidate expired")
        trace = submission_trace.get()
        if trace:
            trace.enter("METADATA")
            trace.marks["p_cycle"] = joint.p_cycle_id or ""
            trace.marks["q_cycle"] = joint.q_cycle_id or ""
            trace.marks["revision"] = str(joint.state_revision)
        isolated = self._check_scope(joint, manual)
        async with asyncio.timeout_at(trace.deadline if trace else None):
            plan = await self._plan_for(bindings, manual is not None)
        if trace:
            trace.enter("PREPARE")
        periodic = (
            trace is not None
            and math.isfinite(trace.deadline)
            and request_id is None
            and manual is None
            and not (self.trials and self.trials.active)
        )
        request_key = uuid.uuid4().hex if request_id is None else request_id
        if periodic:
            request_key = f"cycle-{time.time_ns()}-{request_key}"
        if request_id is not None and request_id.startswith("cycle-"):
            raise CommanderAdapterError("reserved cycle identity")
        if not request_key.strip():
            raise CommanderAdapterError("missing Commander request identity")
        if trace:
            trace.request_id = request_key
        operations: dict[str, str] = {}
        if self.trials and not manual:
            joint, operations = await self.trials.prepare(joint, request_key)
        request = cmd.SubmitCommandsRequest(request_id=request_key)
        deadline = Timestamp()
        expiry = joint.expires_at
        if periodic and trace is not None:
            expiry = min(expiry, time.time() + trace.deadline - time.monotonic())
        deadline.FromDatetime(datetime.fromtimestamp(expiry, UTC))
        touched: list[str] = []
        channels: list[str] = []
        for item in joint.setpoints:
            for channel, value in (("p", item.p_set), ("q", item.q_set)):
                if value is None:
                    continue
                point = plan.points.get((item.device_id, channel))
                if point is None:
                    raise CommanderAdapterError("missing declared Commander command mapping")
                if not math.isfinite(value):
                    raise CommanderAdapterError("nonfinite control setpoint")
                binding, unit, template = point
                command = request.commands.add()
                command.CopyFrom(template)
                command.expires_at.CopyFrom(deadline)
                try:
                    command.value.double_value = business_number(value, binding.unit, unit)
                except ValueError as exc:
                    raise CommanderAdapterError("invalid Commander business value") from exc
                if manual:
                    if (manual.device, manual.channel) != (
                        item.device_id,
                        channel,
                    ) or manual.value != value:
                        raise CommanderAdapterError("manual command binding mismatch")
                    command.operation_id = manual.operation
                elif operations:
                    command.operation_id = operations[item.device_id]
                touched.append(item.device_id)
                channels.append(channel)
        if not request.commands:
            raise CommanderAdapterError("empty batch cannot be submitted")

        if len({(item.device_id, item.point_id) for item in request.commands}) != len(
            request.commands
        ):
            raise CommanderAdapterError("duplicate Commander command target")

        async with self._lock:
            if request_key in self._tracked or self._check_scope(joint, manual) != isolated:
                raise CommanderAdapterError("unresolved or duplicate Commander request")
            if time.time() >= joint.expires_at or (trace and time.monotonic() >= trace.deadline):
                raise CommanderAdapterError("joint candidate expired during verification")
            if trace:
                trace.enter("REVALIDATE")
            if not manual and self.validate_submission:
                self.validate_submission(joint, time.time())
            if trace:
                trace.enter("JOURNAL")
            # Record before network transmit: cancellation or timeout cannot prove no write.
            trial = self.trials.status if self.trials and operations else None
            pending = TrackedRequest(
                trial_id=trial.trial_id if trial else "",
                round_index=trial.round_index if trial else 0,
                request_id=request_key,
                cycle_ids=tuple(x for x in (joint.p_cycle_id, joint.q_cycle_id) if x is not None),
                command_devices=tuple(touched),
                dispatch_config_hash=joint.config_hash,
                point_ids=tuple(item.point_id for item in request.commands),
                command_ids=(),
                accepted=False,
                progress="UNKNOWN",
                io_settled=False,
            )
            if manual:
                if len(request.commands) != 1 or not recheck or time.time() >= joint.expires_at:
                    raise CommanderAdapterError("invalid manual command deadline or scope")
                recheck()
                book = self.manual
                book.db.execute("BEGIN IMMEDIATE")
                try:
                    book.reserve(
                        request_key,
                        manual,
                        request.commands[0].value.double_value,
                        joint.config_hash,
                    )
                    self._persist(pending, new=True)
                    book.db.commit()
                except BaseException:
                    book.db.rollback()
                    raise
            elif not periodic:
                if self.trials:
                    self.trials.fence(request_key, joint.expires_at)
                # 在同一提交锁内等待落盘。取消时先收回线程，绝不在退出后发出 RPC。
                durable = asyncio.create_task(asyncio.to_thread(self._persist, pending, new=True))
                try:
                    await asyncio.shield(durable)
                except asyncio.CancelledError:
                    await durable
                    self._settle(request_key, None)
                    raise
                try:
                    if self.validate_submission:
                        self.validate_submission(joint, time.time())
                    if self._check_scope(joint, manual) != isolated:
                        raise CommanderAdapterError("control scope changed during commit")
                except Exception:
                    self._settle(request_key, None)
                    raise
            self._unresolved.add(request_key)
            self._tracked[request_key] = pending
            # 仅同一请求的查询等待回执，其他周期可独立进入。
            if self.trials:
                self.trials.fence(request_key, joint.expires_at)
            submitted_ns = time.time_ns()
            if submitted_ns >= int(joint.expires_at * 1e9) or (
                trace and time.monotonic() >= trace.deadline
            ):
                # 本地确定未调用 RPC，保留已写日志，按原身份结算。
                if not periodic:
                    self._settle(request_key, "ISOLATED" if manual else None)
                self._unresolved.discard(request_key)
                self._tracked.pop(request_key, None)
                raise CommanderAdapterError("joint candidate expired before handoff")
            if periodic:
                self._automatic[request_key] = joint.setpoints
                self._sending.add(request_key)
            else:
                self._ordinary_sending[request_key] = asyncio.Event()
        try:
            try:
                try:
                    if trace:
                        trace.enter("COMMAND_RPC")
                        trace.rpc_started = True
                    receipt = await _rpc_reply(
                        stub.SubmitCommands(request, timeout=self._timeout, metadata=self._metadata)
                    )
                finally:
                    if self.archive and self.archive.timing_enabled:
                        for child, axis in zip(request.commands, channels, strict=True):
                            self.archive.timing(
                                device=child.device_id,
                                signal="submit",
                                at=submitted_ns,
                                revision=joint.config_hash,
                                cycle=pending.cycle_for(axis),
                                request=request_key,
                                detail={
                                    "T18": str(submitted_ns),
                                    "returned_ns": str(time.time_ns()),
                                    "channel": axis,
                                },
                            )
            except grpc.aio.AioRpcError as exc:
                # 仅结算明确绑定本批载荷的接纳前拒绝。传输失败仍需查询原请求。
                fingerprint = hashlib.sha256(
                    request.SerializeToString(deterministic=True)
                ).hexdigest()
                proofs = [
                    value
                    for key, value in (exc.trailing_metadata() or ())
                    if key == "windhub-admission-denied"
                ]
                if exc.code() not in {
                    grpc.StatusCode.PERMISSION_DENIED,
                    grpc.StatusCode.RESOURCE_EXHAUSTED,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    grpc.StatusCode.INVALID_ARGUMENT,
                } or proofs != [fingerprint]:
                    raise
                receipt = cmd.SubmitCommandsResponse(request_id=request_key, accepted=False)
            if trace:
                trace.enter("RECEIPT")
            if receipt.request_id != request_key:
                raise CommanderAdapterError("Commander receipt request identity mismatch")
            progress = "ACCEPTED" if receipt.accepted else "REJECTED"
            ids = tuple(receipt.command_ids)
            if not receipt.accepted and ids:
                raise CommanderAdapterError("rejection contains command identities")
            if receipt.accepted and (
                len(ids) != len(touched) or not all(ids) or len(set(ids)) != len(ids)
            ):
                raise CommanderAdapterError("invalid Commander receipt command identities")
            tracked = replace(
                pending,
                accepted=receipt.accepted,
                io_settled=not receipt.accepted,
                progress=progress,
                command_ids=ids,
                submitted_ns=submitted_ns,
            )
            if receipt.accepted:
                if not periodic:
                    self._persist(tracked)
                if manual:
                    self.manual.acknowledge(request_key, manual.receipt)
                if self.archive and self.archive.timing_enabled:
                    for child, channel, ident in zip(request.commands, channels, ids, strict=True):
                        _, unit, _ = plan.points[child.device_id, channel]
                        self.archive.timing(
                            device=child.device_id,
                            signal="binding",
                            at=submitted_ns,
                            revision=joint.config_hash,
                            cycle=tracked.cycle_for(channel),
                            request=request_key,
                            command=ident,
                            detail={"channel": channel},
                        )
                        self.archive.offer(
                            device=child.device_id,
                            stage="output",
                            signal=child.point_id,
                            value=child.value.double_value,
                            source_ns=submitted_ns,
                            unit=unit,
                            revision=joint.config_hash,
                            cycle=tracked.cycle_for(channel),
                            request=request_key,
                            command=ident,
                            trial=trial.trial_id if trial else "",
                            round_no=trial.round_index if trial else 0,
                        )
            else:
                if not periodic:
                    self._settle(request_key, "ISOLATED" if manual else None)
                self._unresolved.discard(request_key)
            if receipt.accepted:
                self._tracked[request_key] = tracked
            else:
                self._tracked.pop(request_key)
                self._automatic.pop(request_key, None)
            if (
                receipt.accepted
                and manual is None
                and not trial
                and not (self.trials and self.trials.active)
            ):
                self._automatic[request_key] = joint.setpoints
        finally:
            self._sending.discard(request_key)
            gate = self._ordinary_sending.pop(request_key, None)
            if gate is not None:
                gate.set()
        return tracked

    async def query(self, request_id: str) -> tuple[TrackedRequest, cmd.GetRequestResultResponse]:
        """Query the existing request result and release quarantine only at settled
        terminal state."""
        gate = self._ordinary_sending.get(request_id)
        if gate is not None:
            await gate.wait()
        if request_id in self._sending:
            raise CommanderAdapterError("receipt pending")
        async with self._lock:
            stub = self._stub
            if stub is None:
                raise CommanderAdapterError("Commander is not connected")
            previous = self._tracked.get(request_id)
            if previous is None or request_id not in self._unresolved:
                raise CommanderAdapterError("unknown Commander request identity")
        try:
            result = await _rpc_reply(
                stub.GetRequestResult(
                    cmd.GetRequestResultRequest(request_id=request_id),
                    timeout=self._timeout,
                    metadata=self._metadata,
                )
            )
        except (grpc.RpcError, TimeoutError):
            async with self._lock:
                if self._tracked.get(request_id) is previous:
                    self._isolations.pop(request_id, None)
                    self._tracked[request_id] = replace(previous, progress="UNKNOWN")
            raise
        async with self._lock:
            if self._stub is not stub or self._tracked.get(request_id) is not previous:
                raise CommanderAdapterError("stale Commander query")
            self._isolations.pop(request_id, None)
            # 不完整或错配的响应不得继续使用普通连续控制许可。
            self._tracked[request_id] = replace(previous, progress="UNKNOWN")
            if result.request_id != request_id:
                raise CommanderAdapterError("Commander result identity mismatch")
            ids = tuple(item.command_id for item in result.commands)
            points = tuple(item.point_id for item in result.commands)
            devices = tuple(item.device_id for item in result.commands)
            if (
                devices != previous.command_devices
                or len(set(zip(devices, points, strict=True))) != len(points)
                or not all(ids)
                or len(set(ids)) != len(ids)
                or not all(points)
                or (previous.point_ids and points != previous.point_ids)
                or (previous.command_ids and ids != previous.command_ids)
            ):
                raise CommanderAdapterError("Commander result batch identity mismatch")
            if result.state in {"ACCEPTED", "EXECUTING"} and any(
                child.state == "UNKNOWN" or child.outcome == "UNKNOWN" for child in result.commands
            ):
                raise CommanderAdapterError("unresolved child in active Commander result")
            settled = _is_settled(result)
            if settled and self.trials:
                settled = await self.trials.settle(request_id, result)
            periodic = request_id.startswith("cycle-") and request_id in self._automatic
            manual_status = (
                self.manual.confirmed(request_id, result) if settled and not periodic else None
            )
            if manual_status == "PENDING":
                settled = False
            current = replace(
                previous,
                progress=result.state or "UNKNOWN",
                io_settled=settled,
                point_ids=points,
                command_ids=ids,
            )
            if settled:
                if not periodic:
                    self._settle(request_id, manual_status)
                self._unresolved.discard(request_id)
                self._automatic.pop(request_id, None)
            else:
                if not periodic:
                    self._persist(current)
                if (
                    request_id in self._automatic
                    and previous.accepted
                    and not previous.trial_id
                    and not result.io_settled
                    and result.state == "UNKNOWN"
                    and _terminal_outcomes_match(result)
                    and all(c.io_settled or c.state == "UNKNOWN" for c in result.commands)
                ):
                    affected = frozenset(c.device_id for c in result.commands if not c.io_settled)
                    if affected:
                        self._isolations[request_id] = affected
            if settled:
                self._tracked.pop(request_id)
            else:
                self._tracked[request_id] = current
        return current, result

    async def poll_unresolved(
        self,
    ) -> tuple[tuple[TrackedRequest, cmd.GetRequestResultResponse], ...]:
        completed = []
        failure: Exception | None = None
        # 单笔异常不能吞掉已结算的其他请求，也不能使后续身份永久得不到回查。
        for request_id in tuple(self._unresolved):
            if request_id in self._sending:
                continue
            try:
                completed.append(await self.query(request_id))
            except (CommanderAdapterError, grpc.RpcError, TimeoutError) as exc:
                failure = exc
                logging.getLogger(__name__).warning(
                    "Commander query failed request=%s type=%s", request_id, type(exc).__name__
                )
        if failure is not None and not completed:
            raise failure
        return tuple(completed)

    @property
    def unresolved_count(self) -> int:
        return len(self._unresolved)

    @property
    def unresolved(self) -> frozenset[str]:
        return frozenset(self._unresolved)
