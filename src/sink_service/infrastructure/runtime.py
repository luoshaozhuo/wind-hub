"""Sink Main supervisor: never open target I/O or JetStream in the gRPC process."""

from __future__ import annotations

import asyncio
import json
import logging
import multiprocessing
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess
from typing import Any

from core.application.runtime_reload import RestartRequiredError
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.application.history_buffer import FIELDS
from sink_service.application.metrics_snapshot import MetricValue
from sink_service.infrastructure.ipc import wait_response
from sink_service.infrastructure.ownership import OwnershipJournal
from sink_service.infrastructure.runtime_config import RuntimeSinkPlan, routing_digest, sink_plan
from sink_service.infrastructure.worker_process import (
    MAX_IPC_FRAME_BYTES,
    sink_worker_entry,
)

_LOG = logging.getLogger(__name__)
_ROLES = ("realtime", "reliable")


@dataclass(frozen=True, slots=True)
class SinkEvent:
    event_id: int
    occurred_at: datetime
    severity: str
    code: str
    detail: str


@dataclass(slots=True)
class _Child:
    role: str
    process: BaseProcess
    connection: Connection
    generation: str
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    uncertain_request_id: str = ""
    reader: asyncio.Task[dict[str, Any]] | None = None
    pending_command: str = ""
    pending_new_hash: str = ""
    status: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, dict[str, float | int | str]] = field(default_factory=dict)
    error: str = ""


class SinkRuntime:
    """One Main and exactly two child process roles, supervised by bounded IPC."""

    def __init__(self, source: CurrentRuntimeConfig) -> None:
        self.source = source
        self.plan: RuntimeSinkPlan = sink_plan(source)
        self._children: dict[str, _Child] = {}
        self._staging: dict[str, _Child] = {}
        self._reload_quarantined = False
        self._resuming: asyncio.Task[None] | None = None
        self._started = False
        self._closed = False
        self._operations = asyncio.Lock()
        self._monitor: asyncio.Task[None] | None = None
        self._stopped_tasks: set[str] = set()
        self._events: deque[SinkEvent] = deque(maxlen=512)
        self._next_event_id = 0
        self._retry_after: dict[str, float] = {}
        self._retries: dict[str, int] = {}
        self.journal = OwnershipJournal(source, lambda: self.plan.service_id, _ROLES)

    def _mark_unsafe(self, role: str) -> None:
        self.journal.unsafe_roles.add(role)
        self.record("NATIVE_IO_FENCE_UNKNOWN", role, "ERROR")

    def record(self, code: str, detail: str, severity: str = "INFO") -> None:
        self._next_event_id += 1
        self._events.append(
            SinkEvent(self._next_event_id, datetime.now(UTC), severity, code, detail[:1024])
        )

    def events(self) -> tuple[SinkEvent, ...]:
        return tuple(self._events)

    async def _launch(
        self,
        role: str,
        *,
        source: CurrentRuntimeConfig | None = None,
        stopped: set[str] | None = None,
        staging: bool = False,
    ) -> _Child:
        selected = source if source is not None else self.source
        stopped_ids = stopped if stopped is not None else self._stopped_tasks
        ctx = multiprocessing.get_context("spawn")
        main_pipe, child_pipe = ctx.Pipe(duplex=True)
        activation_gate = ctx.Event()
        process = ctx.Process(
            target=sink_worker_entry,
            args=(
                child_pipe,
                role,
                selected.config.SerializeToString(deterministic=True),
                selected.config_hash,
                tuple(sorted(stopped_ids)),
                activation_gate,
                tuple(str(path) for path in self.journal.fence_paths(role, selected)),
            ),
            name=f"sink-{role}",
            daemon=False,
        )
        try:
            # Child preflights read-only dependencies without a physical claim.
            # Activation precedes target I/O. History workers also acquire the endpoint lock.
            process.start()
            prepared = await wait_response(main_pipe, 20.0)
            if (
                prepared.get("type") != "PREPARED"
                or prepared.get("role") != role
                or prepared.get("generation") != selected.config_hash
            ):
                raise RuntimeError(f"Sink {role} preflight failed: {prepared}")
            if not process.is_alive() or process.pid is None:
                raise RuntimeError(f"Sink {role} preflight process exited")
            if role != "reliable":
                self.journal.claim_fence(role, selected)
            if not process.is_alive():
                raise RuntimeError(f"Sink {role} preflight worker exited before activation")
            if role != "reliable":
                self.journal.activate_fence(role, process.pid)
            activation_gate.set()
        except BaseException:
            main_pipe.close()
            spawned = process.pid is not None
            if spawned and process.is_alive():
                # Before activation, the child is blocked on its gate. If the
                # gate was signaled, termination is UNKNOWN and the fence stays.
                process.terminate()
                await asyncio.to_thread(process.join, 5.0)
                if process.is_alive():
                    process.kill()
                    await asyncio.to_thread(process.join, 5.0)
            if (
                role in self.journal.fence_owned
                and not activation_gate.is_set()
                and (not spawned or not process.is_alive())
            ):
                try:
                    self.journal.discard_unactivated_fence(role)
                except (OSError, ValueError, RestartRequiredError):
                    self._mark_unsafe(role)
            elif role in self.journal.fence_owned or role in self.journal.unsafe_roles:
                self._mark_unsafe(role)
            if spawned and not process.is_alive():
                process.close()
            raise
        finally:
            child_pipe.close()
        child = _Child(role, process, main_pipe, selected.config_hash)
        if staging:
            self._staging[role] = child
        else:
            self._children[role] = child
        try:
            response = await wait_response(main_pipe, 20.0)
            if response.get("type") != "READY" or response.get("role") != role:
                raise RuntimeError(f"Sink {role} child did not confirm READY: {response}")
            if response.get("generation") != selected.config_hash:
                raise RuntimeError(f"Sink {role} child returned wrong generation")
            child.status = response["deliveries"]
            self.record("WORKER_READY", role)
            return child
        except BaseException:
            # Preserve ownership until stop() has observed the child PID exit.
            child.error = "startup handshake failed"
            self.record("WORKER_START_FAILED", role, "ERROR")
            raise

    @staticmethod
    async def _receive(child: _Child, timeout: float) -> dict[str, Any]:
        """调用方取消后保留唯一读者，避免两个线程争抢同一帧。"""
        if child.reader is None:
            child.reader = asyncio.create_task(wait_response(child.connection, timeout))
        try:
            response = await asyncio.shield(child.reader)
        except asyncio.CancelledError:
            raise
        except Exception:
            child.reader = None
            raise
        child.reader = None
        return response

    async def _reap_uncertain(self, child: _Child, deadline: float | None = None) -> None:
        if not child.uncertain_request_id:
            return
        if not child.process.is_alive():
            child.error = "worker exited with an unresolved IPC operation"
            return
        if deadline is None and child.reader is not None and not child.reader.done():
            raise RuntimeError("prior Sink IPC operation remains unsettled")
        try:
            response = await self._receive(
                child, 0 if deadline is None else max(0, deadline - time.monotonic())
            )
        except TimeoutError as exc:
            # 原读者可能只持有监督轮询的短时限。停机可使用剩余预算等同一请求。
            if deadline is None or deadline <= time.monotonic():
                raise RuntimeError("prior Sink IPC operation remains unsettled") from exc
            response = await self._receive(child, deadline - time.monotonic())
        if response.get("request_id") != child.uncertain_request_id:
            raise RuntimeError("Sink worker IPC response association mismatch")
        child.uncertain_request_id = ""
        if response.get("ok") and child.pending_command == "REPIN":
            child.generation = child.pending_new_hash
            child.metrics = {}
        child.pending_command = ""
        child.pending_new_hash = ""
        if not response.get("ok"):
            child.error = str(response.get("error", "worker operation failed"))
        if "deliveries" in response and isinstance(response["deliveries"], dict):
            child.status = response["deliveries"]

    async def _call(
        self,
        child: _Child,
        command: str,
        *,
        delivery_id: str = "",
        new_hash: str = "",
        budget: dict[str, int] | None = None,
        offset: int = 0,
        timeout: float = 10.0,
        final: bool = False,
    ) -> dict[str, Any]:
        async with child.lock:
            deadline = time.monotonic() + timeout if command == "SHUTDOWN" else None
            async with asyncio.timeout(timeout if deadline is not None else None):
                await self._reap_uncertain(child, deadline)
            if not child.process.is_alive():
                raise RuntimeError(f"Sink {child.role} process has terminated")
            if child.generation != self.plan.config_hash and command not in ("REPIN", "SHUTDOWN"):
                raise RuntimeError("worker generation reconciliation required")
            request_id = uuid.uuid4().hex
            request = {
                "request_id": request_id,
                "generation": child.generation,
                "command": command,
                "delivery_id": delivery_id,
                "new_hash": new_hash,
                "offset": offset,
                **({"budget": budget} if budget is not None else {}),
            }
            if deadline is not None:
                # 子进程与本机主进程共用单调时钟。保留一秒报告未决并自主退出。
                request["final"] = final
                request["drain_until"] = (
                    time.monotonic() + deadline - asyncio.get_running_loop().time() - 1.0
                )
            encoded = json.dumps(request, separators=(",", ":")).encode()
            if len(encoded) > MAX_IPC_FRAME_BYTES:
                raise ValueError("Sink IPC command exceeds frame budget")
            # Send may block for a congested child: never block Loop-M.
            child.uncertain_request_id = request_id
            child.pending_command = command
            child.pending_new_hash = new_hash
            # 线程池排队时取消可能根本没有发帧。发送与撤回必须互斥，
            # 一旦线程接手，仍按原请求号等待回执，不能据取消推断未写。
            gate = threading.Lock()
            claimed = False
            withdrawn = False

            def send() -> None:
                nonlocal claimed
                with gate:
                    if withdrawn:
                        return
                    claimed = True
                child.connection.send_bytes(encoded)

            try:
                await asyncio.wait_for(
                    asyncio.to_thread(send),
                    timeout=2.0 if deadline is None else min(2.0, deadline - time.monotonic()),
                )
            except (asyncio.CancelledError, TimeoutError):
                with gate:
                    if not claimed:
                        withdrawn = True
                        child.uncertain_request_id = ""
                        child.pending_command = ""
                        child.pending_new_hash = ""
                raise
            remaining = timeout if deadline is None else deadline - time.monotonic()
            async with asyncio.timeout(remaining if deadline is not None else None):
                response = await self._receive(child, remaining)
            if response.get("request_id") != request_id:
                raise RuntimeError("Sink IPC request correlation mismatch")
            child.uncertain_request_id = ""
            child.pending_command = ""
            child.pending_new_hash = ""
            if not response.get("ok"):
                child.error = str(response.get("error", "worker rejected operation"))
                raise RuntimeError(child.error)
            child.error = ""
            if command == "REPIN":
                child.generation = new_hash
                child.metrics = {}
            if isinstance(response.get("deliveries"), dict):
                child.status = response["deliveries"]
            return response

    async def start(self) -> None:
        if self._started or self._closed:
            raise RuntimeError("Sink supervisor cannot start twice")
        # A failed data-plane role must not hide the Main gRPC endpoint or
        # prevent the other independent role from operating.
        for role in _ROLES:
            try:
                await self._launch(role)
            except (OSError, RuntimeError, TimeoutError, ValueError, RestartRequiredError) as exc:
                self.record("WORKER_NOT_READY", role, "ERROR")
                _LOG.error("Sink %s data plane unavailable: %s", role, exc)
        self._started = True
        self._monitor = asyncio.create_task(self._supervise(), name="sink-supervisor")

    async def _refresh_metrics(self, child: _Child) -> None:
        """完整接收同一代快照后再发布，避免查询读到半张表。"""
        generation = child.generation
        metrics: dict[str, dict[str, float | int | str]] = {}
        cursor = 0
        while True:
            page = await self._call(child, "METRICS", offset=cursor, timeout=2.0)
            if child.generation != generation:
                return
            items = page.get("metrics")
            if not isinstance(items, dict) or not all(isinstance(v, dict) for v in items.values()):
                raise ValueError("invalid Sink metrics page")
            metrics.update(items)
            cursor = page.get("next_offset", 0)
            if not cursor:
                child.metrics = metrics
                return
            if cursor != len(metrics) or not items:
                raise ValueError("invalid Sink metrics cursor")

    async def _supervise(self) -> None:
        while not self._closed:
            if self._reload_quarantined:
                await asyncio.sleep(1)
                continue
            for role in _ROLES:
                if role in self.journal.unsafe_roles:
                    if not self.journal.recover_startup(role, self.source):
                        continue
                    self.record("CLEAN_FENCE_RECOVERED", role)
                child = self._children.get(role)
                if child is None:
                    if time.monotonic() >= self._retry_after.get(role, 0):
                        try:
                            await self._launch(role)
                            self._retries[role] = 0
                        except (OSError, RuntimeError, TimeoutError, ValueError):
                            retries = self._retries.get(role, 0) + 1
                            self._retries[role] = retries
                            self._retry_after[role] = time.monotonic() + min(
                                30.0, 0.5 * (2 ** min(retries, 6))
                            )
                    continue
                if not child.process.is_alive():
                    async with self._operations:
                        await asyncio.to_thread(child.process.join, 0)
                        if role == "reliable" and child.process.exitcode is not None:
                            self.record("WORKER_EXITED", role, "ERROR")
                            self.journal.unsafe_roles.discard(role)
                            child.connection.close()
                            child.process.close()
                            self._children.pop(role, None)
                            continue
                        if child.process.exitcode == 0:
                            try:
                                self.journal.unsafe_roles.discard(role)
                                self.journal.release_fence(role)
                            except (OSError, RuntimeError, RestartRequiredError):
                                self._mark_unsafe(role)
                            else:
                                child.connection.close()
                                child.process.close()
                                self._children.pop(role, None)
                                self.record("WORKER_CLEAN_EXIT", role)
                                continue
                        self._mark_unsafe(role)
                        if child.error != "worker process terminated; data-plane ownership lost":
                            self.record("WORKER_EXITED", role, "ERROR")
                        child.error = "worker process terminated; data-plane ownership lost"
                        for state in child.status.values():
                            if isinstance(state, dict):
                                state["state"] = "FAILED"
                    continue
                try:
                    if child.generation != self.plan.config_hash:
                        await self._call(
                            child,
                            "REPIN",
                            new_hash=self.plan.config_hash,
                            timeout=2.0,
                        )
                    await self._call(child, "STATUS", timeout=2.0)
                    await self._refresh_metrics(child)
                except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
                    if child.error != str(exc):
                        self.record("WORKER_IPC_UNAVAILABLE", role, "ERROR")
                    child.error = str(exc)
            try:
                await asyncio.sleep(1)
            except asyncio.CancelledError:
                return

    async def stop(self) -> None:
        if self._closed and not self._children and not self._staging:
            return
        self._closed = True
        if self._resuming is not None:
            self._resuming.cancel()
            await asyncio.gather(self._resuming, return_exceptions=True)
            self._resuming = None
        if self._monitor is not None:
            self._monitor.cancel()
            await asyncio.gather(self._monitor, return_exceptions=True)
            self._monitor = None
        errors: list[Exception] = []
        async with self._operations:
            if self._resuming is not None:
                self._resuming.cancel()
                self._resuming = None
            # 两类出口独立排空，共用绝对截止，预留失败回收和父进程退出时间。
            deadline = asyncio.get_running_loop().time() + 19.0

            async def drain(role: str) -> None:
                for group in (self._staging, self._children):
                    child = group.get(role)
                    if child is None:
                        continue
                    try:
                        if not child.process.is_alive():
                            # exitcode 0 is possible only after the worker's
                            # finally block has completed its safe I/O shutdown.
                            await asyncio.to_thread(child.process.join, 0)
                            if child.process.exitcode != 0:
                                raise RuntimeError(
                                    f"Sink {role} died without confirmed native I/O release"
                                )
                        else:
                            async with asyncio.timeout_at(deadline):
                                await self._call(
                                    child,
                                    "SHUTDOWN",
                                    final=role == "reliable",
                                    timeout=max(0.01, deadline - asyncio.get_running_loop().time()),
                                )
                        await asyncio.to_thread(child.process.join, 2.0)
                        if child.process.is_alive() or child.process.exitcode != 0:
                            raise RuntimeError(f"Sink {role} native I/O shutdown was not confirmed")
                        self.journal.unsafe_roles.discard(role)
                        if role != "reliable":
                            self.journal.release_fence(role)
                    except Exception as exc:
                        self._mark_unsafe(role)
                        errors.append(exc)
                        # 已回送失败回执的子进程会主动退出，允许其落完异常链。
                        # 无论退出码为何，都不解除本次失败的写入隔离。
                        if not child.uncertain_request_id and child.process.is_alive():
                            await asyncio.to_thread(child.process.join, 1.0)
                    finally:
                        if child.process.is_alive():
                            # Prevent orphan writers; forced exit is explicitly
                            # recorded as an UNKNOWN external side-effect.
                            child.process.terminate()
                            await asyncio.to_thread(child.process.join, 2.0)
                            errors.append(
                                RuntimeError(f"Sink {role} required forced process termination")
                            )
                        if child.process.is_alive():
                            child.process.kill()
                            await asyncio.to_thread(child.process.join, 2.0)
                            errors.append(
                                RuntimeError(
                                    f"Sink {role} required SIGKILL after failed termination"
                                )
                            )
                        # 仅在最终回收时释放唯一 IPC 读者，不能取消在途业务写入。
                        if child.reader is not None:
                            child.reader.cancel()
                            await asyncio.gather(child.reader, return_exceptions=True)
                            child.reader = None
                        child.connection.close()
                        if not child.process.is_alive():
                            child.process.close()
                        group.pop(role, None)

            results = await asyncio.gather(
                *(drain(role) for role in _ROLES), return_exceptions=True
            )
            for result in results:
                if isinstance(result, Exception):
                    errors.append(result)
                elif isinstance(result, BaseException):
                    raise result
            self._started = False
        if errors:
            raise ExceptionGroup("Sink worker shutdown unresolved", errors)

    async def set_delivery(self, delivery_id: str, *, start: bool) -> str:
        async with self._operations:
            if not self._started or self._closed:
                raise RuntimeError("Sink Service is not ready")
            task = next(
                (item for item in self.plan.deliveries if item.delivery_id == delivery_id), None
            )
            if task is None:
                raise LookupError("Delivery does not exist")
            if not task.enabled:
                raise ValueError("Delivery disabled in Configuration")
            if task.mode in self.journal.unsafe_roles:
                raise RuntimeError("Sink target native I/O ownership is fenced UNKNOWN")
            child = self._children.get(task.mode)
            if child is None:
                raise RuntimeError("Sink data-plane role is not ready")
            # Record the intention before the side-effecting IPC. If the child
            # executes STOP but its response is lost, supervisor recovery must
            # not resurrect the manually stopped Delivery.
            if start:
                self._stopped_tasks.discard(delivery_id)
            else:
                self._stopped_tasks.add(delivery_id)
            self.record(
                "DELIVERY_START_REQUESTED" if start else "DELIVERY_STOP_REQUESTED",
                delivery_id,
            )
            try:
                reply = await self._call(
                    child, "START" if start else "STOP", delivery_id=delivery_id
                )
            except Exception:
                self.record("DELIVERY_OUTCOME_UNKNOWN", delivery_id, "WARNING")
                raise
            actual = str(reply["actual_state"])
            self.record(
                "DELIVERY_START" if start else "DELIVERY_STOP",
                f"{delivery_id}:{actual}",
            )
            return actual

    async def _drain_role_set(self, children: dict[str, _Child]) -> None:
        """Confirm OS exit after worker-owned I/O settlement; never kill to apply."""
        for role in reversed(_ROLES):
            child = children.get(role)
            if child is None:
                continue
            if not child.process.is_alive():
                self._mark_unsafe(role)
                raise RestartRequiredError(f"Sink {role} exited without confirmed native release")
            try:
                await self._call(child, "SHUTDOWN", timeout=30.0)
                await asyncio.to_thread(child.process.join, 5.0)
                if child.process.is_alive() or child.process.exitcode != 0:
                    raise RestartRequiredError(
                        f"Sink {role} has not safely released its native I/O"
                    )
                self.journal.unsafe_roles.discard(role)
                if role != "reliable":
                    self.journal.release_fence(role)
            except BaseException:
                self._mark_unsafe(role)
                raise
            child.connection.close()
            child.process.close()
            children.pop(role)

    async def _resume_active_deliveries(self) -> None:
        """Start only still-permitted deliveries after the new DTO is committed."""
        async with self._operations:
            for task in self.plan.deliveries:
                if not task.enabled or task.delivery_id in self._stopped_tasks:
                    continue
                child = self._children.get(task.mode)
                if child is None:
                    self.record("DELIVERY_RESUME_FAILED", task.delivery_id, "ERROR")
                    continue
                try:
                    await self._call(child, "START", delivery_id=task.delivery_id, timeout=20.0)
                except (OSError, RuntimeError, TimeoutError, ValueError):
                    self.record("DELIVERY_RESUME_FAILED", task.delivery_id, "ERROR")

    async def apply_configuration(self, source: CurrentRuntimeConfig) -> None:
        """Stage both replacement data planes idle, then expose one new generation.

        No target or Durable from the candidate starts until both workers have
        confirmed the candidate generation. Old workers must first finish I/O
        and exit; failure keeps the old effective DTO and never enables a
        second consumer for the same physical target.
        """
        candidate = sink_plan(source)
        if routing_digest(source.config.sink) == routing_digest(self.source.config.sink):
            await self.repin_global_hash(source)
            return
        async with self._operations:
            if not self._started or self._closed:
                raise RuntimeError("Sink supervisor cannot Reload while stopped")
            if self.journal.unsafe_roles or self._reload_quarantined:
                raise RestartRequiredError("Sink native ownership is fenced UNKNOWN")
            old_source, old_plan = self.source, self.plan
            old_stops = set(self._stopped_tasks)
            if self._monitor is not None:
                self._monitor.cancel()
                await asyncio.gather(self._monitor, return_exceptions=True)
                self._monitor = None
            # Quota shrink uses a fenced generation replacement, not live
            # mutation of an active worker's admission counters. Every old
            # operation keeps its physical permit until native I/O settles;
            # the candidate with reduced limits cannot admit a write until
            # both old worker processes have exited and the new generation
            # has been committed. If drain fails, retain old ownership/Hash.
            try:
                await self._drain_role_set(self._children)
            except Exception:
                for role in _ROLES:
                    if role not in self._children:
                        try:
                            await self._launch(role)
                        except Exception:
                            self.record("WORKER_RESTORE_FAILED", role, "ERROR")
                self._monitor = asyncio.create_task(self._supervise(), name="sink-supervisor")
                raise
            staged_stop = {item.delivery_id for item in candidate.deliveries if item.enabled}
            try:
                for role in _ROLES:
                    await self._launch(role, source=source, stopped=staged_stop, staging=True)
            except Exception as exc:
                try:
                    await self._drain_role_set(self._staging)
                except Exception:
                    # Staged workers have no active Deliveries and no target
                    # I/O. Still fail closed if the PID cannot be reaped.
                    self.record("STAGED_WORKER_UNSETTLED", "Reload", "ERROR")
                    self._reload_quarantined = True
                    self._monitor = asyncio.create_task(
                        self._supervise(), name="sink-supervisor-quarantined"
                    )
                    raise RestartRequiredError(
                        "Sink staging cleanup unconfirmed; require controlled restart"
                    ) from exc
                self.source, self.plan = old_source, old_plan
                self._stopped_tasks = old_stops
                for role in _ROLES:
                    try:
                        await self._launch(role)
                    except Exception:
                        self.record("WORKER_RESTORE_FAILED", role, "ERROR")
                self._monitor = asyncio.create_task(self._supervise(), name="sink-supervisor")
                raise
            # No await between publication of the candidate and returning to
            # RuntimeReloadManager, which records the newly effective Hash.
            self._children = self._staging
            self._staging = {}
            self._reload_quarantined = False
            self.source, self.plan = source, candidate
            active_ids = {item.delivery_id for item in candidate.deliveries}
            self._stopped_tasks = old_stops.intersection(active_ids)
            self.record("CONFIG_APPLIED", source.config_hash)
            self._monitor = asyncio.create_task(self._supervise(), name="sink-supervisor")
            self._resuming = asyncio.create_task(
                self._resume_active_deliveries(), name="sink-apply-deliveries"
            )

    async def repin_global_hash(self, source: CurrentRuntimeConfig) -> None:
        """Repin a globally changed Hash only when the Sink DTO is identical."""
        async with self._operations:
            if routing_digest(source.config.sink) != routing_digest(self.source.config.sink):
                raise RuntimeError("Sink business DTO change requires safe restart")
            candidate = sink_plan(source)
            old = {
                k: self.plan.service_settings[k] for k in FIELDS if k in self.plan.service_settings
            }
            new = {
                k: candidate.service_settings[k] for k in FIELDS if k in candidate.service_settings
            }
            old_hash = self.plan.config_hash
            applied: list[_Child] = []
            try:
                for role in _ROLES:
                    child = self._children[role]
                    await self._call(
                        child,
                        "REPIN",
                        new_hash=source.config_hash,
                        budget=new if old != new else None,
                    )
                    applied.append(child)
            except Exception:
                # The first worker may have accepted the new hash while the
                # second failed. Do not announce an applied generation.
                # Re-pin the already confirmed workers to the original hash.
                for child in reversed(applied):
                    try:
                        await self._call(
                            child,
                            "REPIN",
                            new_hash=old_hash,
                            budget=old if old != new else None,
                        )
                    except Exception:
                        child.error = "Sink generation reconciliation unconfirmed"
                raise

            self.plan = candidate
            self.source = source
            self.record("CONFIG_APPLIED", source.config_hash)

    @property
    def ready(self) -> bool:
        return (
            self._started
            and not self._closed
            and not self._reload_quarantined
            and not self.journal.unsafe_roles
            and all(
                (child := self._children.get(role)) is not None
                and child.process.is_alive()
                and not child.error
                and not child.uncertain_request_id
                and child.generation == self.plan.config_hash
                for role in _ROLES
            )
        )

    async def diagnose(self, delivery_id: str = "") -> dict[str, dict[str, str]]:
        """Read current worker resource evidence; no business traffic is emitted."""
        result: dict[str, dict[str, str]] = {}
        for role in _ROLES:
            child = self._children.get(role)
            if child is None or not child.process.is_alive():
                result[f"process.{role}"] = {
                    "status": "UNKNOWN",
                    "detail": "worker is unavailable",
                }
                continue
            try:
                reply = await self._call(
                    child,
                    "DIAGNOSE",
                    delivery_id=delivery_id,
                    timeout=3.0,
                )
            except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
                result[f"process.{role}"] = {
                    "status": "UNKNOWN",
                    "detail": type(exc).__name__,
                }
                continue
            stages = reply.get("stages", {})
            if not isinstance(stages, dict):
                result[f"process.{role}"] = {
                    "status": "UNKNOWN",
                    "detail": "invalid worker evidence",
                }
                continue
            for name, values in stages.items():
                if isinstance(values, dict) and values.get("status") in (
                    "PASS",
                    "FAIL",
                    "NOT_RUN",
                    "UNKNOWN",
                ):
                    result[str(name)] = {
                        "status": str(values["status"]),
                        "detail": str(values.get("detail", ""))[:256],
                    }
        return result

    def desired_state(self, delivery_id: str) -> str:
        task = next(
            (item for item in self.plan.deliveries if item.delivery_id == delivery_id),
            None,
        )
        if task is None or not task.enabled or delivery_id in self._stopped_tasks:
            return "STOP"
        return "START"

    def actual_state(self, delivery_id: str) -> str:
        if not self._started or self._closed:
            return "STOPPED"
        item = next(
            (task for task in self.plan.deliveries if task.delivery_id == delivery_id), None
        )
        if item is None:
            return "UNKNOWN"
        if item.mode in self.journal.unsafe_roles:
            return "UNKNOWN"
        child = self._children.get(item.mode)
        if child is None or not child.process.is_alive():
            return "UNKNOWN"
        if child.error or child.uncertain_request_id:
            return "UNKNOWN"
        record = child.status.get(delivery_id)
        if not isinstance(record, dict):
            return "UNKNOWN"
        return str(record.get("state", "UNKNOWN"))

    def last_error(self, delivery_id: str) -> str:
        item = next(
            (task for task in self.plan.deliveries if task.delivery_id == delivery_id), None
        )
        if item is None:
            return "unknown Delivery"
        child = self._children.get(item.mode)
        if child is None:
            return "worker unavailable"
        record = child.status.get(delivery_id)
        detail = str(record.get("error", "")) if isinstance(record, dict) else ""
        return child.error or detail

    def metrics(self) -> dict[str, dict[str, float | int | str]]:
        result: dict[str, dict[str, float | int | str]] = {}
        for role in _ROLES:
            child = self._children.get(role)
            if (
                child is None
                or not child.process.is_alive()
                or child.error
                or child.generation != self.plan.config_hash
                or not child.metrics
            ):
                # 只声明当前不可用，禁止补造业务计数或沿用旧代快照。
                result[f"process.{role}.metrics_snapshot_ready"] = MetricValue(
                    0.0, "boolean", 0, time.time()
                ).as_wire()
                continue
            for name, metric in child.metrics.items():
                scoped = f"process.{role}.{name}" if not name.startswith("delivery.") else name
                result[scoped] = metric
        return result
