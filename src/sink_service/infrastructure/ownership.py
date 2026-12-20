"""Sink Main supervisor: never open target I/O or JetStream in the gRPC process."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from core.application.runtime_reload import RestartRequiredError
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.infrastructure.quota_config import physical_sink_endpoints
from sink_service.infrastructure.runtime_config import sink_plan


class OwnershipJournal:
    """持有代次标记、互斥和恢复证据。服务身份以当前生效计划为准。"""

    def __init__(
        self, source: CurrentRuntimeConfig, service_id: Callable[[], str], roles: tuple[str, ...]
    ) -> None:
        self.service_id = service_id
        # These are conservative crash evidence, not external protocol fencing.
        # The authoritative uniqueness boundary is Configuration's topology gate.
        semantics = Path(os.environ.get("WIND_HUB_SINK_SEMANTICS_DIR", "/app/data/sink/semantics"))
        self.fence_dir = semantics.parent / "fences"
        self.fence_owned: dict[str, tuple[Path, ...]] = {}
        self._fence_tokens: dict[str, str] = {}
        self.unsafe_roles: set[str] = set()
        for role in roles:
            try:
                paths = self.owner_evidence_paths(role, source)
                legacy = self.fence_dir / (
                    f"{hashlib.sha256(f'{self.service_id()}:{role}'.encode()).hexdigest()}.owner"
                )
                recovered = (
                    not self.fence_dir.is_symlink()
                    and not legacy.exists()
                    and self.recover_safe_fences(role, paths)
                )
            except (OSError, RuntimeError, ValueError):
                recovered = False
            if not recovered:
                # A damaged or inaccessible local journal disables only the
                # affected data-plane role, never the Main management RPC.
                self.unsafe_roles.add(role)
        self.startup_unresolved_roles = set(self.unsafe_roles)

    @staticmethod
    def process_start(pid: int) -> str | None:
        """Linux PID start tick disambiguates a dead PID from a reused PID."""
        try:
            fields = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
            return fields.rsplit(")", 1)[1].strip().split()[19]
        except (OSError, IndexError, ValueError):
            return None

    @staticmethod
    def host_identity() -> tuple[str, str]:
        try:
            boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
            namespace = os.readlink("/proc/self/ns/pid")
        except OSError:
            return "", ""
        return boot_id, namespace

    @staticmethod
    def read_fence(path: Path) -> dict[str, Any]:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "r", encoding="utf-8") as source:
            value = json.load(source)
        if not isinstance(value, dict):
            raise ValueError("Sink owner marker is not a mapping")
        return value

    @classmethod
    def pid_has_exited(cls, pid: Any, start: Any) -> bool:
        if type(pid) is not int or pid < 1 or not isinstance(start, str) or not start:
            return False
        current = cls.process_start(pid)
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
        self.fence_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.fence_dir.is_symlink():
            raise RuntimeError("Sink fence directory cannot be a symlink")
        fd = os.open(
            self.fence_dir / ".ownership.lock",
            os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
            0o600,
        )
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def recover_safe_fences(self, role: str, paths: tuple[Path, ...]) -> bool:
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
            records = [self.read_fence(path) for path in existing]
        except (OSError, ValueError):
            return False
        first = records[0]
        token = first.get("token")
        phase = first.get("phase")
        boot_id, namespace = self.host_identity()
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
                or item.get("service_id") != self.service_id()
                or item.get("owner_pid") != first.get("owner_pid")
                or item.get("owner_start") != first.get("owner_start")
                or item.get("boot_id") != boot_id
                or item.get("pid_namespace") != namespace
                for item in records
            )
        ):
            return False
        if not self.pid_has_exited(first.get("owner_pid"), first.get("owner_start")):
            return False
        if phase == "clean":
            if any(
                item.get("worker_pid") != first.get("worker_pid")
                or item.get("worker_start") != first.get("worker_start")
                for item in records
            ):
                return False
            if not self.pid_has_exited(first.get("worker_pid"), first.get("worker_start")):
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
        directory_fd = os.open(self.fence_dir, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    def recover_startup(self, role: str, source: CurrentRuntimeConfig) -> bool:
        # Retry only startup evidence that has become provably
        # safe. UNKNOWN incurred by a running worker is sticky
        # until its native I/O is independently accounted for.
        if role not in self.startup_unresolved_roles:
            return False
        legacy = self.fence_dir / (
            f"{hashlib.sha256(f'{self.service_id()}:{role}'.encode()).hexdigest()}.owner"
        )
        try:
            recovered = (
                not self.fence_dir.is_symlink()
                and not legacy.exists()
                and self.recover_safe_fences(role, self.owner_evidence_paths(role, source))
            )
        except (OSError, RuntimeError, ValueError):
            recovered = False
        if not recovered:
            return False
        self.startup_unresolved_roles.discard(role)
        self.unsafe_roles.discard(role)
        return True

    def owner_evidence_paths(self, role: str, source: CurrentRuntimeConfig) -> tuple[Path, ...]:
        """Also observe prior physical targets owned by this same Service."""
        paths = set(self.fence_paths(role, source))
        if self.fence_dir.is_dir() and not self.fence_dir.is_symlink():
            for candidate in self.fence_dir.glob("*.owner"):
                if candidate in paths:
                    continue
                try:
                    record = self.read_fence(candidate)
                except (OSError, ValueError):
                    continue
                if record.get("service_id") == self.service_id() and record.get("role") == role:
                    paths.add(candidate)
        return tuple(sorted(paths))

    def fence_paths(self, role: str, source: CurrentRuntimeConfig) -> tuple[Path, ...]:
        plan = sink_plan(source)
        endpoints = physical_sink_endpoints(plan, source.config.sink.targets, role)
        return tuple(
            self.fence_dir / f"{hashlib.sha256(endpoint.encode()).hexdigest()}.owner"
            for endpoint in sorted(set(endpoints.values()))
        )

    def claim_fence(self, role: str, source: CurrentRuntimeConfig) -> None:
        with self._ownership_lock():
            self._claim_fence_locked(role, source)

    def _claim_fence_locked(self, role: str, source: CurrentRuntimeConfig) -> None:
        if role in self.unsafe_roles:
            raise RestartRequiredError(f"Sink {role} previous I/O not released")
        if role in self.fence_owned:
            raise RestartRequiredError(f"Sink {role} already owns physical endpoints")
        self.fence_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.fence_dir.is_symlink():
            raise RuntimeError("Sink fence directory cannot be a symlink")
        boot_id, namespace = self.host_identity()
        owner_start = self.process_start(os.getpid())
        if not boot_id or not namespace or owner_start is None:
            raise RuntimeError("Sink cannot prove its local process identity")
        token = uuid.uuid4().hex
        marker = {
            "version": 1,
            "phase": "reserved",
            "token": token,
            "role": role,
            "service_id": self.service_id(),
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
        paths = self.fence_paths(role, source)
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
                    record = self.read_fence(path)
                    if (
                        record.get("token") != token
                        or record.get("service_id") != self.service_id()
                        or record.get("role") != role
                        or record.get("phase") != "reserved"
                    ):
                        raise RestartRequiredError("Sink partial reservation evidence changed")
                for path in reversed(claimed):
                    path.unlink()
                if claimed:
                    self._sync_fence_directory()
            except (OSError, ValueError, RestartRequiredError):
                self.unsafe_roles.add(role)
            raise
        self.fence_owned[role] = tuple(claimed)
        self._fence_tokens[role] = token

    def activate_fence(self, role: str, worker_pid: int) -> None:
        """Persist the actual worker PID before allowing native I/O to start."""
        worker_start = self.process_start(worker_pid)
        if not worker_start:
            raise RuntimeError("Sink worker PID cannot be verified")
        token = self._fence_tokens[role]
        for path in self.fence_owned[role]:
            record = self.read_fence(path)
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

    def discard_unactivated_fence(self, role: str) -> None:
        with self._ownership_lock():
            self._discard_unactivated_fence_locked(role)

    def _discard_unactivated_fence_locked(self, role: str) -> None:
        """Only legal when the spawn activation gate was never signaled."""
        paths = self.fence_owned.get(role, ())
        token = self._fence_tokens.get(role)
        if paths and not token:
            self.unsafe_roles.add(role)
            raise RestartRequiredError("Sink unactivated owner token is missing")
        try:
            for path in paths:
                record = self.read_fence(path)
                if (
                    record.get("version") != 1
                    or record.get("token") != token
                    or record.get("service_id") != self.service_id()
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
            self.unsafe_roles.add(role)
            raise
        self.fence_owned.pop(role, None)
        self._fence_tokens.pop(role, None)

    def release_fence(self, role: str) -> None:
        with self._ownership_lock():
            self._release_fence_locked(role)

    def _release_fence_locked(self, role: str) -> None:
        paths = self.fence_owned.get(role)
        if paths is None or role in self.unsafe_roles:
            raise RestartRequiredError(f"Sink {role} native I/O safety not confirmed")
        token = self._fence_tokens[role]
        for path in paths:
            record = self.read_fence(path)
            if (
                record.get("version") != 1
                or record.get("token") != token
                or record.get("service_id") != self.service_id()
                or record.get("role") != role
            ):
                raise RestartRequiredError("Sink owner evidence changed before release")
        for path in paths:
            path.unlink()
        if paths:
            self._sync_fence_directory()
        del self.fence_owned[role]
        del self._fence_tokens[role]
