"""Audited operator-only recovery of an UNKNOWN Sink ownership marker.

This never infers native I/O settlement from PID death. The operator must
independently fence the target and explicitly attest that no I/O is in flight.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from sink_service.infrastructure.ownership import OwnershipJournal
from sink_service.infrastructure.recovery_window import approve_window

_TICKET = re.compile(r"[A-Za-z0-9._-]{6,128}\Z")


@contextmanager
def _exclusive_directory(directory: Path, *, existing_lock: bool = False) -> Iterator[None]:
    if not directory.is_dir() or directory.is_symlink():
        raise RuntimeError("Sink ownership directory must exist and cannot be a symlink")
    flags = os.O_RDWR | os.O_NOFOLLOW
    fd = os.open(
        directory / ".ownership.lock", flags if existing_lock else flags | os.O_CREAT, 0o600
    )
    try:
        if existing_lock and os.fstat(fd).st_uid != directory.stat().st_uid:
            raise PermissionError("Sink lock UID mismatch")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def _audit(directory: Path, record: dict[str, object]) -> None:
    fd = os.open(
        directory / "operator-recovery.audit.jsonl",
        os.O_CREAT | os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW,
        0o600,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        dirfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)


def _verify_stopped_docker_owner(directory: Path, container_id: str) -> str:
    """Require Docker-daemon proof of a stopped, volume-owning private-PID container."""
    if re.fullmatch(r"[0-9a-f]{64}", container_id) is None:
        raise ValueError("stopped Docker container requires its exact 64-hex ID")
    completed = subprocess.run(
        ["docker", "inspect", "--format", "{{json .}}", container_id],
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    inspect = json.loads(completed.stdout)
    if not isinstance(inspect, dict) or inspect.get("Id") != container_id:
        raise RuntimeError("Docker owner identity cannot be verified")
    state = inspect.get("State")
    host_config = inspect.get("HostConfig")
    if (
        not isinstance(state, dict)
        or state.get("Running") is not False
        or state.get("Pid") != 0
        or state.get("Status") not in {"exited", "dead"}
        or not isinstance(host_config, dict)
        or host_config.get("PidMode", "") not in {"", "private"}
    ):
        raise RuntimeError("Docker owner remains active or has an unsafe PID mode")
    config = inspect.get("Config")
    hostname = config.get("Hostname") if isinstance(config, dict) else None
    if not isinstance(hostname, str) or not container_id.startswith(hostname.lower()):
        raise RuntimeError("stopped Docker hostname does not identify its owner")
    mounts = inspect.get("Mounts")
    if not isinstance(mounts, list) or not any(
        isinstance(item, dict)
        and isinstance(item.get("Source"), str)
        and Path(item["Source"]).is_dir()
        and Path(item["Source"]).resolve() != Path("/")
        and directory.resolve().is_relative_to(Path(item["Source"]).resolve())
        for item in mounts
    ):
        raise RuntimeError("recovery directory is not on the stopped owner's mounted volume")
    return hostname.lower()


def recover_operator_active_fences(
    directory: Path,
    *,
    service_id: str,
    role: str,
    expected_token: str,
    expected_config_hash: str,
    ticket: str,
    confirm_target_fenced: bool,
    confirm_no_inflight_io: bool,
    stopped_container_id: str | None = None,
    settlement_evidence: Path | None = None,
) -> tuple[Path, ...]:
    """Move proven-dead active markers into an audit archive under a shared lock.

    PID death only proves process termination; independent target I/O settlement
    remains the operator's responsibility. Both attestations are mandatory.
    """
    if not confirm_target_fenced or not confirm_no_inflight_io or not _TICKET.fullmatch(ticket):
        raise ValueError("approved ticket and both I/O safety attestations are required")
    if role not in {"realtime", "reliable"} or not service_id:
        raise ValueError("invalid Sink service or role")
    if (
        len(expected_token) != 32
        or any(c not in "0123456789abcdef" for c in expected_token)
        or len(expected_config_hash) != 64
        or any(c not in "0123456789abcdef" for c in expected_config_hash)
    ):
        raise ValueError("exact owner token and configuration hash are required")

    runtime = OwnershipJournal
    uid = directory.stat().st_uid
    external = role == "reliable" and uid != os.geteuid()
    # 跨命名空间需要宿主机 Docker 见证，不向服务账户授予 Docker 权限。
    if external and (os.geteuid() != 0 or not stopped_container_id):
        raise PermissionError("run recovery under the Sink service UID")
    with _exclusive_directory(directory, existing_lock=external):
        boot_id, namespace = runtime.host_identity()
        if not boot_id or not namespace:
            raise RuntimeError("local process identity is not verifiable")
        candidates: list[tuple[Path, dict[str, object]]] = []
        for path in sorted(directory.glob("*.owner")):
            record = runtime.read_fence(path)
            if record.get("service_id") != service_id or record.get("role") != role:
                continue
            if role == "reliable" and path.stat().st_uid != uid:
                raise PermissionError("Sink owner UID mismatch")
            candidates.append((path, record))
        if not candidates:
            raise RuntimeError("matching Sink owner evidence not found")
        cross_namespace = any(record.get("pid_namespace") != namespace for _, record in candidates)
        if external and any(record.get("pid_namespace") == namespace for _, record in candidates):
            raise PermissionError("host recovery requires a private stopped container")
        stopped_hostname = ""
        if cross_namespace:
            if stopped_container_id is None:
                raise RuntimeError("cross-namespace recovery requires stopped Docker owner proof")
            stopped_hostname = _verify_stopped_docker_owner(directory, stopped_container_id)
        for path, record in candidates:
            same_namespace = record.get("pid_namespace") == namespace
            owner_exited = (
                runtime.pid_has_exited(record.get("owner_pid"), record.get("owner_start"))
                and runtime.pid_has_exited(record.get("worker_pid"), record.get("worker_start"))
                if same_namespace
                else (
                    stopped_hostname != ""
                    and record.get("container_id_prefix") == stopped_hostname
                    and stopped_container_id is not None
                    and stopped_container_id.startswith(stopped_hostname)
                )
            )
            if (
                record.get("version") != 1
                or record.get("phase") != "active"
                or record.get("token") != expected_token
                or record.get("config_hash") != expected_config_hash
                or record.get("boot_id") != boot_id
                or not owner_exited
            ):
                raise RuntimeError(f"Sink active owner cannot be safely reclaimed: {path.name}")
        operation = uuid.uuid4().hex
        common: dict[str, object] = {
            "operation_id": operation,
            "timestamp": datetime.now(UTC).isoformat(),
            "service_id": service_id,
            "role": role,
            "config_hash": expected_config_hash,
            "token_sha256": hashlib.sha256(expected_token.encode("ascii")).hexdigest(),
            "ticket": ticket,
            "operator_uid": os.getuid(),
            "target_fenced_attested": True,
            "no_inflight_io_attested": True,
            "cross_namespace": cross_namespace,
            "stopped_container_sha256": (
                hashlib.sha256(stopped_container_id.encode("ascii")).hexdigest()
                if cross_namespace and stopped_container_id is not None
                else ""
            ),
            "paths": [path.name for path, _ in candidates],
        }
        if role == "reliable":
            try:
                common["decision_sha256"] = approve_window(
                    directory,
                    service_id,
                    expected_token,
                    expected_config_hash,
                    settlement_evidence,
                    ticket,
                )
            except (ValueError, RuntimeError, OSError) as exc:
                _audit(directory, {**common, "phase": "FENCED", "reason": type(exc).__name__})
                raise
        _audit(directory, {**common, "phase": "AUTHORIZED"})
        archived: list[tuple[Path, Path]] = []
        try:
            for path, _ in candidates:
                backup = directory / f"{path.name}.recovered.{operation}"
                os.rename(path, backup)
                archived.append((path, backup))
            dirfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(dirfd)
            finally:
                os.close(dirfd)
        except OSError:
            for path, backup in reversed(archived):
                os.rename(backup, path)
            raise
        _audit(directory, {**common, "phase": "COMPLETED"})
        return tuple(backup for _, backup in archived)


def main() -> None:
    """Operator command; never invoked during normal Sink service startup."""
    parser = argparse.ArgumentParser(
        description=(
            "Recover a Sink active owner only after externally fenced target I/O "
            "has been independently verified settled."
        )
    )
    parser.add_argument("--fence-dir", required=True, type=Path)
    parser.add_argument("--service-id", required=True)
    parser.add_argument("--role", choices=("realtime", "reliable"), required=True)
    parser.add_argument("--token", required=True)
    parser.add_argument("--config-hash", required=True)
    parser.add_argument("--ticket", required=True)
    parser.add_argument("--confirm-target-fenced", action="store_true")
    parser.add_argument("--confirm-no-inflight-io", action="store_true")
    parser.add_argument("--stopped-container-id")
    parser.add_argument("--settlement-evidence", type=Path)
    args = parser.parse_args()
    archived = recover_operator_active_fences(
        args.fence_dir,
        service_id=args.service_id,
        role=args.role,
        expected_token=args.token,
        expected_config_hash=args.config_hash,
        ticket=args.ticket,
        confirm_target_fenced=args.confirm_target_fenced,
        confirm_no_inflight_io=args.confirm_no_inflight_io,
        stopped_container_id=args.stopped_container_id,
        settlement_evidence=args.settlement_evidence,
    )
    for path in archived:
        print(f"RECOVERED_ARCHIVE={path}")


if __name__ == "__main__":
    main()
