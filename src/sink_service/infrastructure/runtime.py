"""Sink Main supervisor: never open target I/O or JetStream in the gRPC process."""

from __future__ import annotations

import asyncio
import fcntl
import hashlib
import json
import logging
import multiprocessing
import os
import time
import uuid
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess
from pathlib import Path
from typing import Any

from core.application.runtime_reload import RestartRequiredError
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.infrastructure.quota_config import physical_sink_endpoints
from sink_service.infrastructure.runtime_config import RuntimeSinkPlan, sink_plan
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
        # These are conservative crash evidence, not external protocol fencing.
        # The authoritative uniqueness boundary is Configuration's topology gate.
        semantics = Path(os.environ.get("WIND_HUB_SINK_SEMANTICS_DIR", "/app/data/sink/semantics"))
        self._fence_dir = semantics.parent / "fences"
        self._fence_owned: dict[str, tuple[Path, ...]] = {}
        self._fence_tokens: dict[str, str] = {}
        self._unsafe_roles: set[str] = set()
        for role in _ROLES:
            try:
                paths = self._owner_evidence_paths(role, source)
                legacy = self._fence_dir / (
                    f"{hashlib.sha256(f'{self.plan.service_id}:{role}'.encode()).hexdigest()}.owner"
                )
                recovered = (
                    not self._fence_dir.is_symlink()
                    and not legacy.exists()
                    and self._recover_safe_fences(role, paths)
                )
            except (OSError, RuntimeError, ValueError):
                recovered = False
            if not recovered:
                # A damaged or inaccessible local journal disables only the
                # affected data-plane role, never the Main management RPC.
                self._unsafe_roles.add(role)
        self._startup_unresolved_roles = set(self._unsafe_roles)

    @staticmethod
    def _process_start(pid: int) -> str | None:
        """Linux PID start tick disambiguates a dead PID from a reused PID."""
        try:
            fields = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
            return fields.rsplit(")", 1)[1].strip().split()[19]
        except (OSError, IndexError, ValueError):
            return None

    @staticmethod
    def _host_identity() -> tuple[str, str]:
        try:
            boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
            namespace = os.readlink("/proc/self/ns/pid")
        except OSError:
            return "", ""
        return boot_id, namespace

    @staticmethod
    def _read_fence(path: Path) -> dict[str, Any]:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "r", encoding="utf-8") as source:
            value = json.load(source)
        if not isinstance(value, dict):
            raise ValueError("Sink owner marker is not a mapping")
        return value

    @classmethod
    def _pid_has_exited(cls, pid: Any, start: Any) -> bool:
        if type(pid) is not int or pid < 1 or not isinstance(start, str) or not start:
            return False
        current = cls._process_start(pid)
        if current is not None:
            return current != start
        # /proc may be unavailable for reasons other than process death.
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except (PermissionError, OSError):
            return False
        return False

    @contextmanager
    def _ownership_lock(self) -> Iterator[None]:
        """Serialize ownership journal mutations within one shared filesystem."""
        self._fence_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self._fence_dir.is_symlink():
            raise RuntimeError("Sink fence directory cannot be a symlink")
        fd = os.open(
            self._fence_dir / ".ownership.lock",
            os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
            0o600,
        )
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _recover_safe_fences(self, role: str, paths: tuple[Path, ...]) -> bool:
        with self._ownership_lock():
            return self._recover_safe_fences_locked(role, paths)

    def _recover_safe_fences_locked(self, role: str, paths: tuple[Path, ...]) -> bool:
        """Reclaim only a pre-I/O reservation or a durable clean shutdown.

        Every former process must have exited in the same trusted PID
        namespace and boot epoch. Legacy, active, partial or malformed
        evidence is never silently cleared.
        """
        existing = [path for path in paths if path.exists()]
        if not existing:
            return True
        try:
            records = [self._read_fence(path) for path in existing]
        except (OSError, ValueError):
            return False
        first = records[0]
        token = first.get("token")
        phase = first.get("phase")
        boot_id, namespace = self._host_identity()
        if (
            not isinstance(token, str)
            or not token
            or phase not in ("reserved", "clean")
            or not boot_id
            or not namespace
            or any(
                item.get("version") != 1
                or item.get("phase") != phase
                or item.get("token") != token
                or item.get("role") != role
                or item.get("service_id") != self.plan.service_id
                or item.get("owner_pid") != first.get("owner_pid")
                or item.get("owner_start") != first.get("owner_start")
                or item.get("boot_id") != boot_id
                or item.get("pid_namespace") != namespace
                for item in records
            )
        ):
            return False
        if not self._pid_has_exited(first.get("owner_pid"), first.get("owner_start")):
            return False
        if phase == "clean":
            if any(
                item.get("worker_pid") != first.get("worker_pid")
                or item.get("worker_start") != first.get("worker_start")
                for item in records
            ):
                return False
            if not self._pid_has_exited(first.get("worker_pid"), first.get("worker_start")):
                return False
        # A reserved marker precedes activation; a clean marker was emitted
        # only after the worker's native I/O quota and connections settled.
        try:
            for path in existing:
                path.unlink()
            self._sync_fence_directory()
        except OSError:
            return False
        return True

    def _sync_fence_directory(self) -> None:
        directory_fd = os.open(self._fence_dir, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    def _owner_evidence_paths(self, role: str, source: CurrentRuntimeConfig) -> tuple[Path, ...]:
        """Also observe prior physical targets owned by this same Service."""
        paths = set(self._fence_paths(role, source))
        if self._fence_dir.is_dir() and not self._fence_dir.is_symlink():
            for candidate in self._fence_dir.glob("*.owner"):
                if candidate in paths:
                    continue
                try:
                    record = self._read_fence(candidate)
                except (OSError, ValueError):
                    continue
                if record.get("service_id") == self.plan.service_id and record.get("role") == role:
                    paths.add(candidate)
        return tuple(sorted(paths))

    def _fence_paths(self, role: str, source: CurrentRuntimeConfig) -> tuple[Path, ...]:
        plan = sink_plan(source)
        endpoints = physical_sink_endpoints(plan, source.config.sink.targets, role)
        return tuple(
            self._fence_dir / f"{hashlib.sha256(endpoint.encode()).hexdigest()}.owner"
            for endpoint in sorted(set(endpoints.values()))
        )

    def _claim_fence(self, role: str, source: CurrentRuntimeConfig) -> None:
        with self._ownership_lock():
            self._claim_fence_locked(role, source)

    def _claim_fence_locked(self, role: str, source: CurrentRuntimeConfig) -> None:
        if role in self._unsafe_roles:
            raise RestartRequiredError(f"Sink {role} previous I/O not released")
        if role in self._fence_owned:
            raise RestartRequiredError(f"Sink {role} already owns physical endpoints")
        self._fence_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self._fence_dir.is_symlink():
            raise RuntimeError("Sink fence directory cannot be a symlink")
        boot_id, namespace = self._host_identity()
        owner_start = self._process_start(os.getpid())
        if not boot_id or not namespace or owner_start is None:
            raise RuntimeError("Sink cannot prove its local process identity")
        token = uuid.uuid4().hex
        marker = {
            "version": 1,
            "phase": "reserved",
            "token": token,
            "role": role,
            "service_id": self.plan.service_id,
            "config_hash": source.config_hash,
            "owner_pid": os.getpid(),
            "owner_start": owner_start,
            "boot_id": boot_id,
            "pid_namespace": namespace,
        }
        # Docker's default hostname is the immutable container-ID prefix.
        # Without that identity, cross-namespace recovery remains unavailable.
        hostname = os.environ.get("HOSTNAME", "").lower()
        if (
            len(hostname) >= 12
            and len(hostname) <= 64
            and all(character in "0123456789abcdef" for character in hostname)
        ):
            marker["container_id_prefix"] = hostname
        payload = json.dumps(marker, separators=(",", ":"), sort_keys=True) + "\n"
        paths = self._fence_paths(role, source)
        claimed: list[Path] = []
        try:
            for path in paths:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
                claimed.append(path)
                with os.fdopen(fd, "w", encoding="utf-8") as output:
                    output.write(payload)
                    output.flush()
                    os.fsync(output.fileno())
            self._sync_fence_directory()
        except BaseException:
            # No worker has been spawned and therefore no target I/O exists.
            # Delete only paths this reservation created, never an incumbent.
            try:
                for path in claimed:
                    record = self._read_fence(path)
                    if (
                        record.get("token") != token
                        or record.get("service_id") != self.plan.service_id
                        or record.get("role") != role
                        or record.get("phase") != "reserved"
                    ):
                        raise RestartRequiredError("Sink partial reservation evidence changed")
                for path in reversed(claimed):
                    path.unlink()
                if claimed:
                    self._sync_fence_directory()
            except (OSError, ValueError, RestartRequiredError):
                self._unsafe_roles.add(role)
            raise
        self._fence_owned[role] = tuple(claimed)
        self._fence_tokens[role] = token

    def _activate_fence(self, role: str, worker_pid: int) -> None:
        """Persist the actual worker PID before allowing native I/O to start."""
        worker_start = self._process_start(worker_pid)
        if not worker_start:
            raise RuntimeError("Sink worker PID cannot be verified")
        token = self._fence_tokens[role]
        for path in self._fence_owned[role]:
            record = self._read_fence(path)
            if record.get("token") != token or record.get("phase") != "reserved":
                raise RestartRequiredError("Sink owner reservation was replaced")
            record["phase"] = "active"
            record["worker_pid"] = worker_pid
            record["worker_start"] = worker_start
            fd = os.open(path, os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW)
            with os.fdopen(fd, "w", encoding="utf-8") as output:
                output.write(json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n")
                output.flush()
                os.fsync(output.fileno())
        self._sync_fence_directory()

    def _discard_unactivated_fence(self, role: str) -> None:
        with self._ownership_lock():
            self._discard_unactivated_fence_locked(role)

    def _discard_unactivated_fence_locked(self, role: str) -> None:
        """Only legal when the spawn activation gate was never signaled."""
        paths = self._fence_owned.get(role, ())
        token = self._fence_tokens.get(role)
        if paths and not token:
            self._unsafe_roles.add(role)
            raise RestartRequiredError("Sink unactivated owner token is missing")
        try:
            for path in paths:
                record = self._read_fence(path)
                if (
                    record.get("version") != 1
                    or record.get("token") != token
                    or record.get("service_id") != self.plan.service_id
                    or record.get("role") != role
                    or record.get("phase") not in ("reserved", "active")
                ):
                    raise RestartRequiredError("Sink unactivated owner evidence changed")
            for path in paths:
                path.unlink()
            if paths:
                self._sync_fence_directory()
        except (OSError, ValueError, RestartRequiredError):
            # Unknown ownership must never be silently reclaimed.
            self._unsafe_roles.add(role)
            raise
        self._fence_owned.pop(role, None)
        self._fence_tokens.pop(role, None)

    def _release_fence(self, role: str) -> None:
        with self._ownership_lock():
            self._release_fence_locked(role)

    def _release_fence_locked(self, role: str) -> None:
        paths = self._fence_owned.get(role)
        if paths is None or role in self._unsafe_roles:
            raise RestartRequiredError(f"Sink {role} native I/O safety not confirmed")
        token = self._fence_tokens[role]
        for path in paths:
            record = self._read_fence(path)
            if (
                record.get("version") != 1
                or record.get("token") != token
                or record.get("service_id") != self.plan.service_id
                or record.get("role") != role
            ):
                raise RestartRequiredError("Sink owner evidence changed before release")
        for path in paths:
            path.unlink()
        if paths:
            self._sync_fence_directory()
        del self._fence_owned[role]
        del self._fence_tokens[role]

    def _mark_unsafe(self, role: str) -> None:
        self._unsafe_roles.add(role)
        self.record("NATIVE_IO_FENCE_UNKNOWN", role, "ERROR")

    def record(self, code: str, detail: str, severity: str = "INFO") -> None:
        self._next_event_id += 1
        self._events.append(
            SinkEvent(self._next_event_id, datetime.now(UTC), severity, code, detail[:1024])
        )

    def events(self) -> tuple[SinkEvent, ...]:
        return tuple(self._events)

    @staticmethod
    def _read(connection: Connection) -> dict[str, Any]:
        data = json.loads(connection.recv_bytes(MAX_IPC_FRAME_BYTES))
        if not isinstance(data, dict):
            raise ValueError("invalid Sink worker IPC response")
        return data

    @staticmethod
    async def _wait_response(connection: Connection, timeout: float) -> dict[str, Any]:
        # Poll times out without leaving an untracked blocked recv thread.
        available = await asyncio.to_thread(connection.poll, timeout)
        if not available:
            raise TimeoutError("Sink worker IPC timed out; operation result UNKNOWN")
        return await asyncio.to_thread(SinkRuntime._read, connection)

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
                tuple(str(path) for path in self._fence_paths(role, selected)),
            ),
            name=f"sink-{role}",
            daemon=False,
        )
        try:
            # Child preflights read-only dependencies without a physical claim.
            # It cannot open native target I/O until Main commits its PID fence.
            process.start()
            prepared = await self._wait_response(main_pipe, 20.0)
            if (
                prepared.get("type") != "PREPARED"
                or prepared.get("role") != role
                or prepared.get("generation") != selected.config_hash
            ):
                raise RuntimeError(f"Sink {role} preflight failed: {prepared}")
            if not process.is_alive() or process.pid is None:
                raise RuntimeError(f"Sink {role} preflight process exited")
            self._claim_fence(role, selected)
            if not process.is_alive():
                raise RuntimeError(f"Sink {role} preflight worker exited before activation")
            self._activate_fence(role, process.pid)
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
                role in self._fence_owned
                and not activation_gate.is_set()
                and (not spawned or not process.is_alive())
            ):
                try:
                    self._discard_unactivated_fence(role)
                except (OSError, ValueError, RestartRequiredError):
                    self._mark_unsafe(role)
            elif role in self._fence_owned or role in self._unsafe_roles:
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
            response = await self._wait_response(main_pipe, 20.0)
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

    async def _reap_uncertain(self, child: _Child) -> None:
        if not child.uncertain_request_id:
            return
        if not child.process.is_alive():
            child.error = "worker exited with an unresolved IPC operation"
            return
        if not await asyncio.to_thread(child.connection.poll, 0):
            raise RuntimeError("prior Sink IPC operation remains unsettled")
        response = await asyncio.to_thread(self._read, child.connection)
        if response.get("request_id") != child.uncertain_request_id:
            raise RuntimeError("Sink worker IPC response association mismatch")
        child.uncertain_request_id = ""
        if response.get("ok") and child.pending_command == "REPIN":
            child.generation = child.pending_new_hash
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
        offset: int = 0,
        timeout: float = 10.0,
    ) -> dict[str, Any]:
        async with child.lock:
            await self._reap_uncertain(child)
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
            }
            encoded = json.dumps(request, separators=(",", ":")).encode()
            if len(encoded) > MAX_IPC_FRAME_BYTES:
                raise ValueError("Sink IPC command exceeds frame budget")
            # Send may block for a congested child: never block Loop-M.
            child.uncertain_request_id = request_id
            child.pending_command = command
            child.pending_new_hash = new_hash
            await asyncio.wait_for(
                asyncio.to_thread(child.connection.send_bytes, encoded), timeout=2.0
            )
            try:
                response = await self._wait_response(child.connection, timeout)
            except TimeoutError:
                # Do not re-issue a side-effecting command until its original
                # response has been reaped. UNKNOWN is not confirmed failure.
                raise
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
            if isinstance(response.get("deliveries"), dict):
                child.status = response["deliveries"]
            if isinstance(response.get("metrics"), dict):
                if offset == 0:
                    child.metrics = {}
                child.metrics.update(
                    {
                        str(name): item
                        for name, item in response["metrics"].items()
                        if isinstance(item, dict)
                    }
                )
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

    async def _supervise(self) -> None:
        while not self._closed:
            if self._reload_quarantined:
                await asyncio.sleep(1)
                continue
            for role in _ROLES:
                if role in self._unsafe_roles:
                    # Retry only startup evidence that has become provably
                    # safe. UNKNOWN incurred by a running worker is sticky
                    # until its native I/O is independently accounted for.
                    if role not in self._startup_unresolved_roles:
                        continue
                    legacy = self._fence_dir / (
                        f"{hashlib.sha256(f'{self.plan.service_id}:{role}'.encode()).hexdigest()}.owner"
                    )
                    try:
                        recovered = (
                            not self._fence_dir.is_symlink()
                            and not legacy.exists()
                            and self._recover_safe_fences(
                                role, self._owner_evidence_paths(role, self.source)
                            )
                        )
                    except (OSError, RuntimeError, ValueError):
                        recovered = False
                    if not recovered:
                        continue
                    self._startup_unresolved_roles.discard(role)
                    self._unsafe_roles.discard(role)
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
                    # The worker entrypoint returns exitcode 0 only after
                    # worker.stop() has certified native quota/connection drain.
                    # Abnormal exit remains UNKNOWN and is never auto-unfenced.
                    async with self._operations:
                        await asyncio.to_thread(child.process.join, 0)
                        if child.process.exitcode == 0:
                            try:
                                self._unsafe_roles.discard(role)
                                self._release_fence(role)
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
                    cursor = 0
                    while True:
                        page = await self._call(child, "METRICS", offset=cursor, timeout=2.0)
                        cursor = page.get("next_offset", 0)
                        if not cursor:
                            break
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
            for group in (self._staging, self._children):
                for role in reversed(_ROLES):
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
                            await self._call(child, "SHUTDOWN", timeout=30.0)
                        await asyncio.to_thread(child.process.join, 5.0)
                        if child.process.is_alive() or child.process.exitcode != 0:
                            raise RuntimeError(f"Sink {role} native I/O shutdown was not confirmed")
                        self._unsafe_roles.discard(role)
                        self._release_fence(role)
                    except Exception as exc:
                        self._mark_unsafe(role)
                        errors.append(exc)
                    finally:
                        if child.process.is_alive():
                            # Prevent orphan writers; forced exit is explicitly
                            # recorded as an UNKNOWN external side-effect.
                            child.process.terminate()
                            await asyncio.to_thread(child.process.join, 5.0)
                            errors.append(
                                RuntimeError(f"Sink {role} required forced process termination")
                            )
                        if child.process.is_alive():
                            child.process.kill()
                            await asyncio.to_thread(child.process.join, 5.0)
                            errors.append(
                                RuntimeError(
                                    f"Sink {role} required SIGKILL after failed termination"
                                )
                            )
                        child.connection.close()
                        if not child.process.is_alive():
                            child.process.close()
                        group.pop(role, None)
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
            if task.mode in self._unsafe_roles:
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
                self._unsafe_roles.discard(role)
                self._release_fence(role)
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
        if source.config.sink.SerializeToString(deterministic=True) == (
            self.source.config.sink.SerializeToString(deterministic=True)
        ):
            await self.repin_global_hash(source)
            return
        async with self._operations:
            if not self._started or self._closed:
                raise RuntimeError("Sink supervisor cannot Reload while stopped")
            if self._unsafe_roles or self._reload_quarantined:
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
            if source.config.sink.SerializeToString(deterministic=True) != (
                self.source.config.sink.SerializeToString(deterministic=True)
            ):
                raise RuntimeError("Sink business DTO change requires safe restart")
            old_hash = self.plan.config_hash
            applied: list[_Child] = []
            try:
                for role in _ROLES:
                    child = self._children[role]
                    await self._call(child, "REPIN", new_hash=source.config_hash)
                    applied.append(child)
            except Exception:
                # The first worker may have accepted the new hash while the
                # second failed. Do not announce an applied generation.
                # Re-pin the already confirmed workers to the original hash.
                for child in reversed(applied):
                    try:
                        await self._call(child, "REPIN", new_hash=old_hash)
                    except Exception:
                        child.error = "Sink generation reconciliation unconfirmed"
                raise
            from dataclasses import replace

            self.plan = replace(self.plan, config_hash=source.config_hash)
            self.source = source
            self.record("CONFIG_APPLIED", source.config_hash)

    @property
    def ready(self) -> bool:
        return (
            self._started
            and not self._closed
            and not self._reload_quarantined
            and not self._unsafe_roles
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
        if item.mode in self._unsafe_roles:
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
        for child in self._children.values():
            if child.process.is_alive() and not child.error:
                for name, metric in child.metrics.items():
                    scoped = (
                        f"process.{child.role}.{name}" if not name.startswith("delivery.") else name
                    )
                    result[scoped] = metric
        return result
