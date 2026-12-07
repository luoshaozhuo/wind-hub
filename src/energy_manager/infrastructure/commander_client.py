"""Commander gRPC adapter with request-scoped tracking and fail-closed I/O ambiguity.

An accepted batch is not a physical execution success. Transport loss keeps the
same request_id and never triggers an implicit second SubmitCommands.
"""

from __future__ import annotations

import asyncio
import math
import json
import sqlite3
from pathlib import Path
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as cmd_grpc
from contracts import common_pb2 as common
from energy_manager.application.services.joint_candidate import JointCandidate


class CommanderAdapterError(ValueError):
    """Commander mapping or control preparation is incomplete."""


@dataclass(frozen=True, slots=True)
class CommandBinding:
    device_id: str
    channel: str
    point_id: str
    expected_revision: str
    unit: str

    def __post_init__(self) -> None:
        if (
            not self.device_id or self.channel not in {"p", "q"}
            or not self.point_id or not self.expected_revision
            or self.unit not in {"kW", "kvar"}
        ):
            raise CommanderAdapterError("unverified Commander command binding")


@dataclass(frozen=True, slots=True)
class TrackedRequest:
    request_id: str
    cycle_ids: tuple[str, ...]
    command_devices: tuple[str, ...]
    accepted: bool
    progress: str
    io_settled: bool


class CommanderClient:
    """A single gRPC client session; all submissions explicitly fenced by revision."""

    def __init__(
        self, endpoint: str, *, token: str, timeout_s: float,
        journal_path: Path | None = None,
    ) -> None:
        if not endpoint or not token or not math.isfinite(timeout_s) or timeout_s <= 0:
            raise CommanderAdapterError("Commander connection requires endpoint, token and timeout")
        self._endpoint = endpoint
        self._metadata = (("authorization", f"Bearer {token}"),)
        self._timeout = timeout_s
        self._channel: grpc.aio.Channel | None = None
        self._stub: cmd_grpc.CommanderServiceStub | None = None
        self._tracked: dict[str, TrackedRequest] = {}
        self._unresolved: set[str] = set()
        self._journal_path = journal_path
        self._journal: sqlite3.Connection | None = None
        self._lock = asyncio.Lock()

    def _persist(self, tracked: TrackedRequest, *, new: bool = False) -> None:
        journal = self._journal
        if journal is None:
            raise CommanderAdapterError("durable Commander request journal is unavailable")
        try:
            if new:
                journal.execute(
                    "INSERT INTO pending(request_id,cycle_ids,command_devices,accepted,progress)"
                    " VALUES(?,?,?,?,?)",
                    (
                        tracked.request_id,
                        json.dumps(tracked.cycle_ids),
                        json.dumps(tracked.command_devices),
                        int(tracked.accepted),
                        tracked.progress,
                    ),
                )
            else:
                journal.execute(
                    "UPDATE pending SET accepted=?,progress=? WHERE request_id=?",
                    (int(tracked.accepted), tracked.progress, tracked.request_id),
                )
        except sqlite3.Error as exc:
            raise CommanderAdapterError("cannot durably journal Commander request") from exc

    def _settle(self, request_id: str) -> None:
        if self._journal is None:
            raise CommanderAdapterError("durable journal is unavailable")
        try:
            self._journal.execute(
                "DELETE FROM pending WHERE request_id=?", (request_id,)
            )
        except sqlite3.Error as exc:
            raise CommanderAdapterError("unable to settle durable Commander request") from exc

    async def open(self) -> None:
        if self._channel is not None:
            return
        if self._journal_path is None:
            raise CommanderAdapterError("persistent Commander request journal is required")
        try:
            self._journal_path.parent.mkdir(parents=True, exist_ok=True)
            journal = sqlite3.connect(
                self._journal_path, isolation_level=None, timeout=2.0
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
                "progress TEXT NOT NULL)"
            )
            self._journal = journal
            for row in journal.execute("SELECT * FROM pending"):
                ident = str(row["request_id"])
                if not ident or ident in self._tracked:
                    raise CommanderAdapterError("corrupt Commander journal identity")
                cycles = tuple(json.loads(row["cycle_ids"]))
                devices = tuple(json.loads(row["command_devices"]))
                if not all(isinstance(x, str) for x in (*cycles, *devices)):
                    raise CommanderAdapterError("corrupt Commander journal payload")
                self._tracked[ident] = TrackedRequest(
                    request_id=ident,
                    cycle_ids=cycles,
                    command_devices=devices,
                    accepted=bool(row["accepted"]),
                    progress=str(row["progress"]),
                    io_settled=False,
                )
                self._unresolved.add(ident)
        except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
            raise CommanderAdapterError("failed to restore durable Commander journal") from exc
        self._channel = grpc.aio.insecure_channel(self._endpoint)
        self._stub = cmd_grpc.CommanderServiceStub(self._channel)

    async def close(self) -> None:
        if self._channel is not None:
            await self._channel.close()
            self._channel = None
            self._stub = None
        if self._journal is not None:
            self._journal.close()
            self._journal = None

    async def health(self) -> bool:
        """Prove that the real Commander query endpoint is responding."""
        stub = self._stub
        if stub is None:
            return False
        reply = await stub.ListDevices(
            cmd.ListDevicesRequest(page_size=1),
            timeout=self._timeout,
            metadata=self._metadata,
        )
        return reply is not None

    async def verify(self, bindings: tuple[CommandBinding, ...]) -> None:
        """Use Commander authoritative point metadata and current revision."""
        stub = self._stub
        if stub is None:
            raise CommanderAdapterError("Commander is not connected")
        for binding in bindings:
            device = await stub.GetDevice(
                common.ObjectId(id=binding.device_id),
                timeout=self._timeout, metadata=self._metadata,
            )
            if device.device.revision != binding.expected_revision:
                raise CommanderAdapterError("Commander device revision differs from applied config")
            token = ""
            point = None
            seen_tokens: set[str] = set()
            while True:
                points = await stub.ListPoints(
                    cmd.ListPointsRequest(
                        device_id=binding.device_id, page_size=500,
                        page_token=token,
                    ),
                    timeout=self._timeout, metadata=self._metadata,
                )
                for entry in points.points:
                    if entry.point_id == binding.point_id:
                        if point is not None:
                            raise CommanderAdapterError("duplicate Commander point identity")
                        point = entry
                next_token = points.next_page_token
                if not next_token:
                    break
                if next_token == token or next_token in seen_tokens:
                    raise CommanderAdapterError("Commander pagination made no progress")
                seen_tokens.add(next_token)
                token = next_token
            if (
                point is None or not point.writable
                or point.unit != binding.unit
                or point.revision != binding.expected_revision
            ):
                raise CommanderAdapterError("Commander point is not writable under expected revision")

    async def submit(
        self,
        joint: JointCandidate,
        bindings: tuple[CommandBinding, ...],
        *,
        now_utc: float,
        request_id: str | None = None,
    ) -> TrackedRequest:
        """One call per prepared decision; timeouts remain quarantined as UNKNOWN."""
        stub = self._stub
        if stub is None:
            raise CommanderAdapterError("Commander is not connected")
        if not math.isfinite(now_utc) or now_utc >= joint.expires_at:
            raise CommanderAdapterError("joint candidate expired")
        # Verify every current Commander revision and PointMetadata before
        # building a new write: startup verification is not a perpetual grant.
        await self.verify(bindings)
        index = {(item.device_id, item.channel): item for item in bindings}
        if len(index) != len(bindings):
            raise CommanderAdapterError("duplicate Commander point mapping")
        request_key = request_id or uuid.uuid4().hex
        if not request_key:
            raise CommanderAdapterError("missing Commander request identity")
        request = cmd.SubmitCommandsRequest(request_id=request_key)
        deadline = Timestamp()
        deadline.FromDatetime(datetime.fromtimestamp(joint.expires_at, UTC))
        touched: list[str] = []
        for item in joint.setpoints:
            for channel, value in (("p", item.p_set), ("q", item.q_set)):
                if value is None:
                    continue
                binding = index.get((item.device_id, channel))
                if binding is None:
                    raise CommanderAdapterError("missing declared Commander command mapping")
                if not math.isfinite(value):
                    raise CommanderAdapterError("nonfinite control setpoint")
                command = request.commands.add(
                    device_id=item.device_id,
                    point_id=binding.point_id,
                    expected_revision=binding.expected_revision,
                    expires_at=deadline,
                )
                command.value.double_value = value
                touched.append(item.device_id)
        if not request.commands:
            raise CommanderAdapterError("empty batch cannot be submitted")

        async with self._lock:
            if request_key in self._tracked or self._unresolved:
                raise CommanderAdapterError("unresolved or duplicate Commander request")
            # Record before network transmit: cancellation or timeout cannot prove no write.
            pending = TrackedRequest(
                request_id=request_key,
                cycle_ids=tuple(
                    x for x in (joint.p_cycle_id, joint.q_cycle_id) if x is not None
                ),
                command_devices=tuple(touched),
                accepted=False,
                progress="UNKNOWN",
                io_settled=False,
            )
            self._persist(pending, new=True)
            self._unresolved.add(request_key)
            self._tracked[request_key] = pending
        try:
            receipt = await stub.SubmitCommands(
                request, timeout=self._timeout, metadata=self._metadata
            )
        except (grpc.RpcError, TimeoutError, asyncio.CancelledError):
            # Caller queries the SAME request_id; never blindly retry SubmitCommands.
            raise
        if receipt.request_id != request_key:
            raise CommanderAdapterError("Commander receipt request identity mismatch")
        progress = "ACCEPTED" if receipt.accepted else "REJECTED"
        tracked = TrackedRequest(
            request_id=request_key,
            cycle_ids=self._tracked[request_key].cycle_ids,
            command_devices=tuple(touched),
            accepted=receipt.accepted,
            progress=progress,
            io_settled=False,
        )
        async with self._lock:
            if receipt.accepted:
                self._persist(tracked)
            else:
                self._settle(request_key)
                self._unresolved.discard(request_key)
            self._tracked[request_key] = tracked
        return tracked

    async def query(self, request_id: str) -> tuple[TrackedRequest, cmd.GetRequestResultResponse]:
        """Query the existing request result and release quarantine only at settled terminal state."""
        stub = self._stub
        if stub is None:
            raise CommanderAdapterError("Commander is not connected")
        previous = self._tracked.get(request_id)
        if previous is None:
            raise CommanderAdapterError("unknown Commander request identity")
        result = await stub.GetRequestResult(
            cmd.GetRequestResultRequest(request_id=request_id),
            timeout=self._timeout, metadata=self._metadata,
        )
        if result.request_id != request_id:
            raise CommanderAdapterError("Commander result identity mismatch")
        expected = {
            "SUCCEEDED": "CONFIRMED_SUCCESS",
            "FAILED": "CONFIRMED_FAILURE",
            "UNKNOWN": "UNKNOWN",
            "INTERRUPTED": "NOT_SENT",
            "EXPIRED": "NOT_SENT",
            "CANCELLED": "NOT_SENT",
        }
        terminal = bool(result.commands) and all(
            item.state in expected and item.outcome == expected[item.state]
            for item in result.commands
        )
        # Physical I/O settle is independent of command success. UNKNOWN is
        # not released merely because a transport request returned.
        settled = result.io_settled and terminal and all(
            item.io_settled and item.outcome != "UNKNOWN"
            for item in result.commands
        )
        current = TrackedRequest(
            request_id=request_id,
            cycle_ids=previous.cycle_ids,
            command_devices=previous.command_devices,
            accepted=previous.accepted,
            progress=result.state or "UNKNOWN",
            io_settled=settled,
        )
        async with self._lock:
            if settled:
                self._settle(request_id)
                self._unresolved.discard(request_id)
            else:
                self._persist(current)
            self._tracked[request_id] = current
        return current, result

    async def poll_unresolved(
        self,
    ) -> tuple[tuple[TrackedRequest, cmd.GetRequestResultResponse], ...]:
        completed = []
        for request_id in tuple(self._unresolved):
            completed.append(await self.query(request_id))
        return tuple(completed)

    @property
    def unresolved(self) -> frozenset[str]:
        return frozenset(self._unresolved)
