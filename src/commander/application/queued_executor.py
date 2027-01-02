"""Per-device FIFO dispatcher with durable decisions and safe native I/O ownership."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import logging
import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator, Callable, Sequence
from datetime import UTC, datetime
from time import time_ns
from typing import Any

from commander.application.admission import (
    AdmissionFullError,
    AdmissionUnavailableError,
    DeviceUnavailableError,
    check_capacity,
    replay,
)
from commander.application.command_write import CommandWriter, SerialWriteError, WriteBudget
from commander.application.control import CommandControl
from commander.application.device_queue import (
    QueueEntry,
    QueueOccupancy,
    drain_device,
    select_batch,
)
from commander.application.io_ownership import Permits, Sessions, confirm_remote
from commander.application.ports.write import (
    AuthorizedWriteSession,
    ExpiredBeforeSendError,
    OperationCheck,
    ReplySession,
    SessionFactory,
)
from commander.application.settlement import (
    IsolationEvidence,
    serial_terminal_changes,
)
from commander.domain.command import (
    AcceptedCommand,
    CommandOutcome,
    CommandResult,
    CommandSpec,
    CommandState,
)
from core.application.protocol_contract import (
    ProtocolWrite,
    ProtocolWriteResult,
    WriteOutcome,
)

logger = logging.getLogger(__name__)


class QueuedExecutor:
    """Serialize each device and count native connect/write against a global gate.

    A timeout detaches only the caller, never the native task. The device stays
    blocked after ambiguous I/O, while global capacity is released only when
    the native task actually settles. A new session requires durable isolation.
    """

    def __init__(
        self,
        control: CommandControl,
        session_factory: SessionFactory,
        authorize: Callable[[CommandSpec], bool],
        prepare_write: Callable[[CommandSpec], ProtocolWrite],
        *,
        operation_check: OperationCheck | None = None,
        continuous_outputs: frozenset[tuple[str, str]] = frozenset(),
        global_capacity: int = 32,
        queue_timeout: float = 5.0,
        connect_timeout: float = 3.0,
        write_timeout: float = 3.0,
        max_queued_batches_per_device: int = 10,
        max_queued_batches_global: int = 1000,
        idle_timeout: float = 30.0,
        max_batch_points: int = 10,
        max_request_id_bytes: int = 128,
        initially_blocked: frozenset[str] = frozenset(),
    ) -> None:
        if (
            global_capacity < 1
            or max_queued_batches_per_device < 1
            or max_queued_batches_global < 1
            or max_batch_points < 1
            or max_request_id_bytes < 1
        ):
            raise ValueError("capacities must be positive")
        if min(queue_timeout, connect_timeout, write_timeout, idle_timeout) <= 0:
            raise ValueError("timeouts must be positive")
        self._continuous_outputs = continuous_outputs
        self._started_ns = time_ns()
        # 每个连续点只缓存一份已退出队列的槽，仍有原生操作持有的命令对象保持不可变。
        self._slots: dict[tuple[str, str], QueueEntry | None] = dict.fromkeys(continuous_outputs)
        self._group_buffers: dict[str, list[CommandSpec]] = {
            device: [] for device, _ in continuous_outputs
        }
        self._control = control
        self._admission_lock = asyncio.Lock()
        self._registering: dict[str, str] = {}
        self._registration_changed = asyncio.Event()
        self._registration_limit = global_capacity
        self._reservations = 0
        self._admissions: set[asyncio.Task[tuple[AcceptedCommand, ...]]] = set()
        self._pool = Sessions(session_factory, idle_timeout)
        self._authorize = authorize
        self._writer = CommandWriter(control, authorize, operation_check, time.monotonic)
        self._prepare_write = prepare_write
        self._permits = Permits(global_capacity)
        self._queue_timeout = queue_timeout
        self._connect_timeout = connect_timeout
        self._write_timeout = write_timeout
        self._device_batch_limit = max_queued_batches_per_device
        self._global_batch_limit = max_queued_batches_global
        self._max_batch_points = max_batch_points
        self._max_request_id_bytes = max_request_id_bytes
        self._signals: dict[str, asyncio.Event] = {}
        self._timers: set[asyncio.TimerHandle] = set()
        self._deadline_tasks: set[asyncio.Task[None]] = set()
        self._queues: dict[str, deque[QueueEntry]] = defaultdict(deque)
        self._retiring: set[str] = set()
        self._workers: dict[str, asyncio.Task[None]] = {}
        self._occupancy = QueueOccupancy()
        self._entries: dict[str, QueueEntry] = {}
        self._blocked: set[str] = set(initially_blocked)
        self._recovered_blocked: set[str] = set(initially_blocked)
        self._reloading: set[str] = set()
        self._native: set[asyncio.Task[Any]] = set()
        self._native_by_device: dict[str, set[asyncio.Task[Any]]] = defaultdict(set)
        self._closing_connections: dict[str, str] = {}
        self._evidence = IsolationEvidence()
        self._auto_recovery: set[asyncio.Task[bool]] = set()
        self._reconciling: dict[str, asyncio.Task[bool]] = {}
        self._review_queue: deque[str] = deque()
        self._closed = False
        self._fatal = False
        self._storage_admission_open = True

    async def accept(
        self,
        commands: Sequence[CommandSpec],
        *,
        caller_id: str,
        request_id: str,
    ) -> tuple[AcceptedCommand, ...]:
        """Do not revoke an in-progress admission on gRPC cancellation."""
        # 周期请求在准入锁内无挂起点。唤醒设备后直接返回，避免排到全部设备回调之后。
        if caller_id == "energy_manager" and request_id.startswith("cycle-"):
            return await self._accept_persist_and_queue(
                tuple(commands), caller_id=caller_id, request_id=request_id
            )
        operation = asyncio.create_task(
            self._accept_persist_and_queue(
                tuple(commands), caller_id=caller_id, request_id=request_id
            ),
            name="commander:request-admission",
        )
        self._admissions.add(operation)
        operation.add_done_callback(self._admission_completed)
        return await asyncio.shield(operation)

    def _admission_completed(self, task: asyncio.Task[tuple[AcceptedCommand, ...]]) -> None:
        self._admissions.discard(task)
        if task.cancelled():
            return
        failure = task.exception()
        if failure is not None:
            logger.error("Commander request admission failed: %s", failure)

    @contextlib.asynccontextmanager
    async def _admission_slot(
        self, commands: Sequence[CommandSpec] = (), caller: str = "", request: str = ""
    ) -> AsyncIterator[None]:
        """独立的网关单点登记可共用一次落盘，同设备、同身份及整批操作保持顺序。"""
        independent = caller == "gateway" and len(commands) == 1 and not commands[0].operation_id
        async with self._admission_lock:
            if not independent:
                while self._registering:
                    self._registration_changed.clear()
                    await self._registration_changed.wait()
                yield
                return
            device = commands[0].device_id
            while (
                device in self._registering
                or request in self._registering.values()
                or len(self._registering) >= self._registration_limit
            ):
                self._registration_changed.clear()
                await self._registration_changed.wait()
            self._registering[device] = request
        try:
            yield
        finally:
            del self._registering[device]
            self._registration_changed.set()

    async def _accept_persist_and_queue(
        self,
        commands: Sequence[CommandSpec],
        *,
        caller_id: str,
        request_id: str,
    ) -> tuple[AcceptedCommand, ...]:
        """Validate and register the batch according to its command semantics."""
        if not request_id.strip() or len(request_id.encode("utf-8")) > self._max_request_id_bytes:
            raise ValueError("request_id is empty or exceeds configured byte limit")
        async with self._admission_slot(commands, caller_id, request_id):
            continuous = caller_id == "energy_manager" and request_id.startswith("cycle-")
            gateway_setpoint = (
                caller_id == "gateway"
                and request_id.startswith("gw-")
                and len(commands) == 1
                and commands[0].operation_id is None
                and commands[0].expires_at is not None
                and type(commands[0].value) in (float, int)
                and (commands[0].device_id, commands[0].point_id) in self._continuous_outputs
            )
            if continuous or gateway_setpoint:
                # 内存请求仅在本次进程生命周期内有效，不能借标识绕过授权。
                parts = request_id.split("-")
                if (
                    len(parts) != 3
                    or not parts[1].isascii()
                    or not parts[1].isdigit()
                    or not self._started_ns <= int(parts[1]) <= time_ns()
                    or len(parts[2]) != 32
                    or any(c not in "0123456789abcdef" for c in parts[2])
                    or not all(
                        not c.operation_id
                        and c.expires_at is not None
                        and (c.device_id, c.point_id) in self._continuous_outputs
                        for c in commands
                    )
                ):
                    raise AdmissionUnavailableError("invalid time-bound control scope")
                previous = self._control.cached_request(request_id, caller_id)
            else:
                previous = await self._control.get_request(request_id, caller_id)
            if previous:
                return replay(previous, commands)
            if not continuous and not gateway_setpoint:
                await self._control.ensure_unreserved(request_id, caller_id)
            if self._closed or self._fatal:
                raise AdmissionUnavailableError("dispatcher unavailable")
            if not self._storage_admission_open:
                raise AdmissionFullError("SQLite admission capacity exhausted")
            if len(commands) > self._max_batch_points:
                raise AdmissionFullError("batch point limit exceeded")
            for item in commands:
                await self._writer.check_operation(item, caller_id)
            if self._closed or self._fatal or not self._storage_admission_open:
                raise AdmissionUnavailableError("admission closed while checking permission")
            try:
                writes = check_capacity(
                    commands,
                    self._occupancy,
                    self._device_batch_limit,
                    self._global_batch_limit - self._reservations,
                    self._reloading,
                    self._blocked,
                    self._authorize,
                    self._prepare_write,
                )
            except DeviceUnavailableError as exc:
                # 退出临界区前取证，避免事后查询混入下一次换代。
                device = exc.device_id
                logger.warning(
                    "Commander admission snapshot request_sha256=%s device_sha256=%s "
                    "blocked=%s reloading=%s recovered=%s closing=%s pending=%d native=%d",
                    hashlib.sha256(request_id.encode()).hexdigest(),
                    hashlib.sha256(device.encode()).hexdigest(),
                    device in self._blocked,
                    device in self._reloading,
                    device in self._recovered_blocked,
                    device in self._closing_connections,
                    len(self._evidence.pending.get(device, ())),
                    len(self._native_by_device.get(device, ())),
                )
                raise
            loop = asyncio.get_running_loop()
            started = time.monotonic()
            # 已授权的有时限连续设定复用内存受理，独立网关请求不复用 EM 组批槽。
            # T1 等待期间预占全局批次额度。释放至登记队列之间不让出事件循环。
            self._reservations += 1
            try:
                accepted = await self._control.accept(
                    commands,
                    caller_id=caller_id,
                    request_id=request_id,
                    continuous=continuous or gateway_setpoint,
                )
            finally:
                self._reservations -= 1
            if self._closed:
                # Shutdown may start while admission is pending.
                # Never enqueue fresh commands after the dispatcher closes.
                self._control.complete_many(
                    tuple(
                        (
                            command.command_id,
                            CommandState.INTERRUPTED,
                            CommandOutcome.NOT_SENT,
                            "SERVICE_STOPPING",
                        )
                        for command in accepted
                    )
                )
                return accepted
            # 只替换形状完全相同且整组未发的连续设定。操作、脉冲和调用方构成边界。
            groups: dict[str, list[CommandSpec]] = defaultdict(list)
            for command in accepted:
                device = command.spec.device_id
                if continuous and device not in groups:
                    bucket = self._group_buffers[device]
                    bucket.clear()
                    groups[device] = bucket
                groups[device].append(command.spec)
            replaceable_devices = set()
            for device, specs in groups.items():
                points = tuple(s.point_id for s in specs)
                if (
                    len(set(points)) != len(points)
                    or len({s.config_reference for s in specs}) != 1
                    or any(
                        s.operation_id or (device, s.point_id) not in self._continuous_outputs
                        for s in specs
                    )
                ):
                    continue
                replaceable_devices.add(device)
                queue = self._queues[device]
                if not queue:
                    continue
                last = queue[-1].command
                old_group = tuple(
                    e
                    for e in queue
                    if e.command.request_id == last.request_id
                    and e.command.caller_id == last.caller_id
                )
                if (
                    last.caller_id != caller_id
                    or tuple(e.command.spec.point_id for e in old_group) != points
                    or any(
                        not e.replaceable
                        or e.gate_acquired
                        or e.terminal_in_queue
                        or e.done
                        or e.command.spec.config_reference != specs[0].config_reference
                        for e in old_group
                    )
                ):
                    continue
                for old in old_group:
                    old.terminal_in_queue = True
                try:
                    self._control.complete_many(
                        tuple(
                            (
                                e.command.command_id,
                                CommandState.INTERRUPTED,
                                CommandOutcome.NOT_SENT,
                                "SUPERSEDED",
                            )
                            for e in old_group
                        )
                    )
                except Exception as exc:
                    self._fail_waiters(exc)
                    raise
                for old in old_group:
                    self._retire_queued(old)
            if continuous:
                for bucket in groups.values():
                    bucket.clear()
            deadlines: dict[float, list[str]] = defaultdict(list)
            base = loop.time()
            wall = datetime.now(UTC)
            for command, write in zip(accepted, writes, strict=True):
                spec = command.spec
                replaceable = spec.device_id in replaceable_devices
                key = (spec.device_id, spec.point_id)
                deadline = started + self._queue_timeout
                if spec.expires_at is not None:
                    deadline = min(deadline, base + (spec.expires_at - wall).total_seconds())
                deadlines[deadline].append(command.command_id)
                cached = self._slots.get(key) if continuous else None
                if cached is not None and cached.done and cached.gate_acquired and replaceable:
                    entry = cached
                    entry.reset(command, write, deadline)
                else:
                    entry = QueueEntry(command, write, deadline, replaceable=replaceable)
                    if continuous and replaceable:
                        self._slots[key] = entry
                self._entries[command.command_id] = entry
                self._queues[command.spec.device_id].append(entry)
                self._occupancy.add(command)
            for due, identities in deadlines.items():
                self._schedule_deadline(loop, due, identities)
            for device_id in groups:
                self._ensure_worker(device_id)
            return accepted

    def _schedule_deadline(
        self, loop: asyncio.AbstractEventLoop, due: float, identities: list[str]
    ) -> None:
        """同截止时刻只用一个定时器，混合批次逐项释放未发请求。"""

        def expire_batch() -> None:
            self._timers.discard(timer)
            for ident in identities:
                current = self._entries.get(ident)
                if current is not None and not current.gate_acquired and not current.done:
                    self._schedule_expiry(current)

        timer = loop.call_at(due, expire_batch)
        self._timers.add(timer)

    async def _terminate_queued(self, entry: QueueEntry, state: CommandState, code: str) -> None:
        if entry.done or entry.terminal_in_queue:
            return
        # Claim the queued entry before finalizing its in-memory state.
        entry.terminal_in_queue = True
        try:
            await self._unsent(entry.command.command_id, state, code)
        except Exception as exc:
            self._fail_waiters(exc)
            raise
        self._retire_queued(entry)

    def _retire_queued(self, entry: QueueEntry) -> None:
        if entry.wakeup is not None:
            entry.wakeup.set()
        queue = self._queues[entry.command.spec.device_id]
        if queue and queue[0] is not entry and entry in queue:
            queue.remove(entry)
            self._occupancy.remove(entry)
            self._entries.pop(entry.command.command_id, None)
            if not entry.done:
                entry.finish()

    def _schedule_expiry(self, entry: QueueEntry) -> None:
        task = asyncio.create_task(self._expire_queued(entry, entry.command.command_id))
        self._deadline_tasks.add(task)
        task.add_done_callback(self._deadline_tasks.discard)

    async def _expire_unsent(self, entry: QueueEntry) -> None:
        expiry = entry.command.spec.expires_at
        code = "EXPIRED" if expiry is not None and expiry <= datetime.now(UTC) else "QUEUE_TIMEOUT"
        await self._terminate_queued(entry, CommandState.EXPIRED, code)

    async def _expire_queued(self, entry: QueueEntry, ident: str) -> None:
        if entry.command.command_id != ident:
            return
        if entry.done or entry.terminal_in_queue or entry.gate_acquired:
            return
        try:
            state = await self._control.get_command(entry.command.command_id)
            if (
                entry.command.command_id != ident
                or entry.gate_acquired
                or state is None
                or state.state is not CommandState.ACCEPTED
            ):
                return
            await self._expire_unsent(entry)
        except Exception as exc:
            self._fail_waiters(exc)

    async def wait(self, command_id: str) -> CommandResult | None:
        entry = self._entries.get(command_id)
        if entry is not None and not entry.done:
            if entry.finished is None:
                entry.finished = asyncio.get_running_loop().create_future()
            await asyncio.shield(entry.finished)
        return await self._control.get_command(command_id)

    async def drain_task(self, device_id: str) -> None:
        """入口已关闭。等待越过 T1 的入队操作完成，不取消已经进入协议的 I/O。"""
        async with self._admission_slot():
            worker = self._workers.get(device_id)
        if worker is not None and not worker.done():
            self._retiring.add(device_id)
            self._signals[device_id].set()
            try:
                await asyncio.wait(
                    {worker},
                    timeout=self._queue_timeout + self._connect_timeout + self._write_timeout,
                )
            finally:
                self._retiring.discard(device_id)
        if device_id in self._group_buffers and not self.task_pending(device_id):
            await self.quiesce_devices(frozenset({device_id}))

    def task_pending(self, device_id: str) -> int:
        depth = self.device_queue_depth(device_id)
        return max(
            depth, len(self._evidence.pending.get(device_id, ())), int(device_id in self._blocked)
        )

    async def quiesce_devices(self, device_ids: frozenset[str]) -> frozenset[str]:
        """Stop admissions and writes for changed devices until reload finishes."""
        self._reloading.update(device_ids)
        failed: set[str] = set()
        try:
            for device_id in sorted(device_ids):
                worker = self._workers.get(device_id)
                if worker is not None and not worker.done():
                    self._signals[device_id].set()
                    try:
                        await asyncio.wait_for(
                            asyncio.shield(worker),
                            timeout=self._queue_timeout
                            + self._connect_timeout
                            + self._write_timeout,
                        )
                    except TimeoutError:
                        self._blocked.add(device_id)
                        failed.add(device_id)
                        continue
                if device_id in self._blocked:
                    if not await self.isolate_device(device_id):
                        failed.add(device_id)
                    continue
                session = self._pool.active.get(device_id)
                if session is not None:
                    closing = self._pool.close_task(device_id, session)
                    try:
                        await asyncio.wait_for(
                            asyncio.shield(closing),
                            timeout=self._connect_timeout,
                        )
                    except Exception:
                        self._blocked.add(device_id)
                        failed.add(device_id)
                    else:
                        self._pool.closing.pop(device_id, None)
                        self._pool.active.pop(device_id, None)
            return frozenset(failed)
        finally:
            self._reloading.difference_update(device_ids)

    def set_storage_admission(self, open_for_new_commands: bool) -> None:
        """Close new admissions at storage stop threshold; do not cancel accepted I/O."""
        self._storage_admission_open = open_for_new_commands

    @property
    def accepting_commands(self) -> bool:
        return self.operational and self._storage_admission_open

    @property
    def operational(self) -> bool:
        return not self._closed and not self._fatal

    def pending_commands(self) -> int:
        return sum(len(queue) for queue in self._queues.values())

    def device_queue_depth(self, device_id: str) -> int:
        return len(self._queues.get(device_id, ()))

    def in_flight_native(self) -> int:
        return len(self._native) + sum(self._permits.retained.values())

    def blocked_devices(self) -> frozenset[str]:
        return frozenset(self._blocked)

    def inspect_existing_session(self, device_id: str) -> tuple[str, tuple[str, ...]]:
        """Read-only protocol capability observation; never create or poll a session."""
        if device_id in self._blocked:
            return "BLOCKED", ()
        session = self._pool.active.get(device_id)
        if session is None:
            return "NOT_CONNECTED", ()
        if device_id in self._pool.idle_closing or device_id in self._pool.closing:
            return "CLOSING", ()
        return (
            "CONNECTED" if session.is_open() else "DISCONNECTED",
            tuple(sorted(capability.value for capability in session.capabilities())),
        )

    def io_settled(self, command_id: str, state: CommandState, error_code: str | None) -> bool:
        """Use positive isolation evidence for uncertain write/connect I/O."""
        if state is CommandState.INTERRUPTED and error_code in {
            "CONNECT_TIMEOUT",
            "CONNECT_FAILED",
        }:
            return command_id not in self._closing_connections.values()
        if state is CommandState.UNKNOWN or error_code in {"CONNECT_TIMEOUT", "CONNECT_FAILED"}:
            return command_id in self._evidence.settled
        return state in (
            CommandState.SUCCEEDED,
            CommandState.FAILED,
            CommandState.INTERRUPTED,
            CommandState.EXPIRED,
            CommandState.CANCELLED,
        )

    def _ensure_worker(self, device_id: str) -> None:
        task = self._workers.get(device_id)
        if task is None or task.done():
            self._signals[device_id] = asyncio.Event()
            self._workers[device_id] = asyncio.create_task(
                self._run_device(device_id), name=f"commander:{device_id}"
            )

        else:
            self._signals[device_id].set()

    def _fail_waiters(self, error: Exception) -> None:
        """Never strand accepted callers when a command decision fails."""
        self._fatal = True
        for item in tuple(self._entries.values()):
            if item.wakeup is not None:
                item.wakeup.set()
            if not item.done:
                item.finish(error)

    async def _run_device(self, device_id: str) -> None:
        signal = self._signals[device_id]
        queue = self._queues[device_id]

        budget = WriteBudget(self._write_timeout, time.monotonic)

        async def execute(entry: QueueEntry) -> None:
            await self._execute(device_id, entry, budget)

        def fatal() -> bool:
            return self._fatal

        def busy() -> bool:
            return bool(queue)

        try:
            while True:
                await drain_device(
                    queue, self._entries, self._occupancy, execute, fatal, self._fail_waiters
                )
                if (
                    self._closed
                    or self._fatal
                    or device_id in self._reloading
                    or device_id in self._retiring
                    or device_id in self._blocked
                ):
                    return
                signal.clear()
                try:
                    async with asyncio.timeout(self._pool.idle_timeout):
                        await signal.wait()
                except TimeoutError:
                    # 运行中的连续控制设备保留已建立的健康会话，停用、换代和隔离仍按原路径退出。
                    session = self._pool.active.get(device_id)
                    if device_id in self._group_buffers and session and session.is_open():
                        continue
                    await self._pool.expire(device_id, busy, self._blocked)
                    if not queue:
                        return
        finally:
            self._signals.pop(device_id, None)

    async def _unsent(self, command_id: str, state: CommandState, code: str) -> None:
        await self._control.complete(
            command_id,
            state,
            outcome=CommandOutcome.NOT_SENT,
            error_code=code,
        )

    async def _check_before_write(self, entry: QueueEntry, *, queued: bool) -> bool:
        if self._fatal or entry.terminal_in_queue:
            return False
        if self._closed:
            await self._terminate_queued(entry, CommandState.INTERRUPTED, "SERVICE_STOPPING")
            return False
        if entry.command.spec.device_id in self._reloading:
            await self._terminate_queued(entry, CommandState.INTERRUPTED, "CONFIG_RELOADING")
            return False
        if queued and entry.deadline <= time.monotonic():
            await self._expire_unsent(entry)
            return False
        if not self._authorize(entry.command.spec):
            await self._terminate_queued(
                entry, CommandState.INTERRUPTED, "CONFIG_CHANGED_OR_REVOKED"
            )
            return False
        expires = entry.command.spec.expires_at
        if expires is not None and expires <= datetime.now(UTC):
            await self._terminate_queued(entry, CommandState.EXPIRED, "EXPIRED")
            return False
        return True

    async def _execute(self, device_id: str, entry: QueueEntry, budget: WriteBudget) -> None:
        command_id = entry.command.command_id
        if not await self._check_before_write(entry, queued=True):
            return
        if device_id in self._blocked:
            await self._terminate_queued(entry, CommandState.INTERRUPTED, "DEVICE_BLOCKED")
            return

        # Only the FIFO head competes for a global connection/write permit.
        if not await self._permits.acquire(entry):
            if not entry.terminal_in_queue:
                await self._expire_unsent(entry)
            return

        # A global permit ends queue waiting; subsequent connect is not queue time.
        entry.gate_acquired = True
        owns_gate = True
        try:
            if not await self._check_before_write(entry, queued=False):
                return
            session = self._pool.active.get(device_id)
            if session is None:
                try:
                    session = self._pool.open_for(device_id)
                except Exception:
                    await self._unsent(
                        command_id, CommandState.INTERRUPTED, "SESSION_FACTORY_FAILED"
                    )
                    return
            if not session.is_open():
                await self._control.connecting(command_id)
                connect = asyncio.create_task(session.connect())
                connected, owns_gate = await self._await_connect(
                    device_id, connect, self._connect_timeout, command_id
                )
                if not connected:
                    return
            if not await self._check_before_write(entry, queued=False):
                return
            group = select_batch(
                self._queues[device_id], entry, self._max_batch_points, self._authorize
            )
            # Each member shares the acquired permit; no queued timeout may
            # race the in-memory T2 transitions.
            for member in group:
                member.gate_acquired = True
            batch_completed = False
            try:
                # 接纳时已完成转换。发送前仍检查当前授权、配置版本与有效期。
                writes = tuple(member.write for member in group)
                # Record the complete T2 batch in memory before native I/O.
                await self._control.executing_many(
                    tuple(member.command.command_id for member in group)
                )
                if any(
                    member.command.spec.expires_at is not None
                    and member.command.spec.expires_at <= datetime.now(UTC)
                    for member in group
                ):
                    # T2 recorded in memory; no native write invoked.
                    self._control.complete_many(
                        tuple(
                            (
                                member.command.command_id,
                                CommandState.EXPIRED,
                                CommandOutcome.NOT_SENT,
                                "EXPIRED_BEFORE_WRITE",
                            )
                            for member in group
                        )
                    )
                    batch_completed = True
                    return

                def expire_write() -> None:
                    nonlocal owns_gate
                    self._block_late(device_id, self._workers[device_id])
                    owns_gate = False
                    changes = serial_terminal_changes(
                        tuple(item.command.command_id for item in group),
                        tuple(budget.progress),
                        "WRITE_TIMEOUT",
                        unsettled=True,
                        started_count=budget.started,
                    )
                    try:
                        self._evidence.track(device_id, changes)
                        self._control.complete_many(changes)
                    except Exception as failure:
                        self._fail_waiters(failure)
                        raise
                    for member in group:
                        member.finish()

                budget.begin(expire_write)
                try:
                    try:
                        result = await self._writer.write_group(
                            session, writes, budget, tuple(member.command for member in group)
                        )
                        budget.check_return()
                    except asyncio.CancelledError:
                        budget.expire()
                        batch_completed = True
                        return
                    except Exception:
                        if budget.expired:
                            budget.expire()
                            batch_completed = True
                            return
                        raise
                except SerialWriteError as exc:
                    if not exc.current_unconfirmed and isinstance(exc.cause, PermissionError):
                        self._control.complete_many(
                            serial_terminal_changes(
                                tuple(item.command.command_id for item in group),
                                exc.results,
                                "TASK_STOPPED",
                                expired_unsent=isinstance(exc.cause, ExpiredBeforeSendError),
                                unsettled=False,
                                current_unconfirmed=False,
                                started_count=budget.started,
                            )
                        )
                        batch_completed = True
                        return
                    self._blocked.add(device_id)
                    self._permits.retain(device_id)
                    owns_gate = False
                    changes = serial_terminal_changes(
                        tuple(item.command.command_id for item in group),
                        exc.results,
                        type(exc.cause).__name__,
                        unsettled=False,
                        current_unconfirmed=exc.current_unconfirmed,
                    )
                    self._evidence.track(device_id, changes)
                    self._control.complete_many(changes)
                    self._schedule_auto_isolation(device_id)
                except Exception as exc:
                    self._blocked.add(device_id)
                    self._permits.retain(device_id)
                    owns_gate = False
                    changes = serial_terminal_changes(
                        tuple(item.command.command_id for item in group),
                        (),
                        type(exc).__name__,
                        unsettled=True,
                    )
                    self._evidence.track(device_id, changes)
                    self._control.complete_many(changes)
                    self._schedule_auto_isolation(device_id)
                else:
                    results = result if isinstance(result, tuple) else (result,)
                    if len(results) != len(group) or any(
                        not isinstance(actual, ProtocolWriteResult)
                        or actual.point_id != member.command.spec.point_id
                        for member, actual in zip(group, results, strict=False)
                    ):
                        self._blocked.add(device_id)
                        self._permits.retain(device_id)
                        owns_gate = False
                        changes = tuple(
                            (
                                member.command.command_id,
                                CommandState.UNKNOWN,
                                CommandOutcome.UNKNOWN,
                                "WRITE_RESULT_MISMATCH",
                            )
                            for member in group
                        )
                        self._evidence.track(device_id, changes)
                        self._control.complete_many(changes)
                        self._schedule_auto_isolation(device_id)
                    else:
                        uncertain = any(
                            actual.outcome
                            not in (
                                WriteOutcome.CONFIRMED_SUCCESS,
                                WriteOutcome.CONFIRMED_FAILURE,
                            )
                            for actual in results
                        )
                        changes = serial_terminal_changes(
                            tuple(member.command.command_id for member in group),
                            tuple(results),
                            "WRITE_UNKNOWN",
                            unsettled=uncertain,
                        )
                        if uncertain:
                            self._blocked.add(device_id)
                            self._evidence.track(device_id, changes)
                        self._control.complete_many(changes)
                        if uncertain:
                            self._permits.retain(device_id)
                            owns_gate = False
                            self._schedule_auto_isolation(device_id)
                batch_completed = True
            finally:
                budget.clear()
                # Only signal completion after every in-memory terminal decision.
                if batch_completed:
                    for member in group[1:]:
                        if member in self._queues[device_id]:
                            self._queues[device_id].remove(member)
                            self._occupancy.remove(member)
                        self._entries.pop(member.command.command_id, None)
                        if not member.done:
                            member.finish()
        finally:
            if owns_gate:
                self._permits.release()

    async def _await_connect(
        self,
        device_id: str,
        task: asyncio.Task[None],
        timeout: float,
        command_id: str,
    ) -> tuple[bool, bool]:
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
        except (TimeoutError, asyncio.CancelledError):
            # 连接任务没有写权限。写入确定未开始，但仍持有连接资源。
            self._closing_connections[device_id] = command_id
            self._block_late(device_id, task)
            await self._unsent(command_id, CommandState.INTERRUPTED, "CONNECT_TIMEOUT")
            return False, False
        except Exception:
            self._closing_connections[device_id] = command_id
            await self._unsent(command_id, CommandState.INTERRUPTED, "CONNECT_FAILED")
            session = self._pool.active[device_id]
            closing = asyncio.create_task(session.close())
            try:
                await asyncio.wait_for(asyncio.shield(closing), timeout=self._connect_timeout)
            except (TimeoutError, asyncio.CancelledError):
                self._block_late(device_id, closing)
                return False, False
            except Exception:
                self._blocked.add(device_id)
                self._permits.retain(device_id)
                return False, False
            self._pool.active.pop(device_id, None)
            self._closing_connections.pop(device_id, None)
            return False, True
        return True, True

    def _block_late(self, device_id: str, native: asyncio.Task[Any]) -> None:
        self._blocked.add(device_id)
        self._permits.retain(device_id)
        self._native.add(native)
        self._native_by_device[device_id].add(native)

        def finished(task: asyncio.Task[Any]) -> None:
            self._native.discard(task)
            self._native_by_device[device_id].discard(task)
            with contextlib.suppress(BaseException):
                task.result()
            # Completion alone is insufficient; verify safe physical close.
            if not self._native_by_device[device_id]:
                self._schedule_auto_isolation(device_id)

        native.add_done_callback(finished)

    def _schedule_auto_isolation(self, device_id: str) -> None:
        if (
            device_id not in self._blocked
            or self._native_by_device[device_id]
            or device_id in self._pool.closing
        ):
            return
        task = asyncio.create_task(self.isolate_device(device_id))
        self._auto_recovery.add(task)

        def settled(completed: asyncio.Task[bool]) -> None:
            self._auto_recovery.discard(completed)
            try:
                completed.result()
            except BaseException:
                self._blocked.add(device_id)

        task.add_done_callback(settled)

    def check_blocked_devices(self) -> None:
        """由看门狗安排有界只读复核，避免单台失联拖慢健康检查。"""
        if not self._review_queue:
            self._review_queue.extend(sorted(self._blocked))
        while self._review_queue and len(self._auto_recovery) < 8:
            device_id = self._review_queue.popleft()
            if device_id not in self._reconciling and (
                device_id in self._recovered_blocked
                or device_id in self._closing_connections
                or self._evidence.pending.get(device_id)
            ):
                self._schedule_auto_isolation(device_id)

    async def isolate_device(self, device_id: str) -> bool:
        """同一设备的并发复核共享一个任务，调用方取消不能中断提交。"""
        task = self._reconciling.get(device_id)
        if task is None:
            if device_id not in self._blocked or self._native_by_device[device_id] or self._fatal:
                return False
            task = asyncio.create_task(self._review_device(device_id))
            self._reconciling[device_id] = task
        return await asyncio.shield(task)

    async def _review_device(self, device_id: str) -> bool:
        try:
            return await self._settle_device(device_id)
        except Exception:
            logger.warning("Commander write settlement unavailable", extra={"device_id": device_id})
            return False
        finally:
            self._reconciling.pop(device_id, None)

    async def _settle_device(self, device_id: str) -> bool:
        recovered = device_id in self._recovered_blocked
        if recovered:
            if self._queues.get(device_id) or self._closed:
                return False
            ids = await self._control.pending_unknown(device_id)
            if not ids:
                return False
            self._evidence.pending[device_id].update(ids)
        pending = tuple(self._evidence.pending.get(device_id, ()))
        session = self._pool.active.get(device_id)
        if session is not None:
            closing = self._pool.close_task(device_id, session)
            try:
                await asyncio.shield(closing)
            finally:
                if closing.done():
                    self._pool.closing.pop(device_id, None)
            self._pool.active.pop(device_id, None)
            self._permits.release_retained(device_id)
            self._closing_connections.pop(device_id, None)
        elif not recovered and not pending:
            return False

        if pending:
            # 原生任务已结束且原连接关闭成功，才可使用同连接同命令的迟到应答。
            # 重启、旧请求、无应答及多条未决绝不共享这份凭证。
            acknowledged = (
                not recovered
                and len(pending) == 1
                and isinstance(session, ReplySession)
                and session.acknowledged(pending[0])
            )
            if recovered or (isinstance(session, AuthorizedWriteSession) and not acknowledged):
                # 关闭本地 gRPC 通道不能取消已进入对端队列的写入。
                self._recovered_blocked.add(device_id)
                if not await confirm_remote(self._pool.factory, device_id, pending):
                    return False
            await self._control.commit_settlement(device_id, pending)

        self._recovered_blocked.discard(device_id)
        self._blocked.discard(device_id)
        self._evidence.confirm(device_id)
        return True

    async def close(self, *, grace_seconds: float = 10.0) -> frozenset[str]:
        """Bound shutdown; keep native tasks and sessions owned when unresolved."""
        if grace_seconds <= 0:
            raise ValueError("grace_seconds must be positive")
        self._closed = True
        admission_pending = False
        try:
            async with asyncio.timeout(grace_seconds), self._admission_slot():
                pass
        except TimeoutError:
            # Preserve the failure signal, but still terminate all already
            # queued commands before returning from shutdown.
            admission_pending = True
        for timer in self._timers:
            timer.cancel()
        self._timers.clear()
        self._slots.clear()
        self._group_buffers.clear()
        for signal in self._signals.values():
            signal.set()
        # A hung FIFO head must never strand later accepted commands. Finalize
        # entries that have not acquired the I/O gate before waiting on workers;
        # the active native operation retains its original ownership.
        for entry in tuple(self._entries.values()):
            if not entry.gate_acquired and not entry.done:
                await self._terminate_queued(entry, CommandState.INTERRUPTED, "SERVICE_STOPPING")
        if self._deadline_tasks:
            _, pending_deadlines = await asyncio.wait(
                tuple(self._deadline_tasks), timeout=grace_seconds
            )
            if pending_deadlines:
                return frozenset({"__deadlines__"})
        workers = tuple(self._workers.values())
        if workers:
            _, pending = await asyncio.wait(workers, timeout=grace_seconds)
            for task in pending:
                # Do not cancel: the task may own a still-active protocol write.
                for device_id, worker in self._workers.items():
                    if worker is task:
                        self._blocked.add(device_id)
        reviews = self._auto_recovery.union(self._reconciling.values())
        if reviews:
            await asyncio.wait(reviews, timeout=grace_seconds)
        for device_id, session in tuple(self._pool.active.items()):
            active_worker: asyncio.Task[None] | None = self._workers.get(device_id)
            if device_id in self._blocked or (
                active_worker is not None and not active_worker.done()
            ):
                self._blocked.add(device_id)
                continue
            closing = self._pool.close_task(device_id, session)
            try:
                await asyncio.wait_for(
                    asyncio.shield(closing),
                    timeout=self._connect_timeout,
                )
            except Exception:
                self._blocked.add(device_id)
            else:
                self._pool.closing.pop(device_id, None)
                self._pool.active.pop(device_id, None)
        blocked = self.blocked_devices()
        return blocked | frozenset({"__admission__"}) if admission_pending else blocked
