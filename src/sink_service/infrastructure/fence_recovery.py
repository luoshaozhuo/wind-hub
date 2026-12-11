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
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from sink_service.infrastructure.runtime import SinkRuntime

_TICKET = re.compile(r"[A-Za-z0-9._-]{6,128}\Z")


@contextmanager
def _exclusive_directory(directory: Path) -> Iterator[None]:
    if not directory.is_dir() or directory.is_symlink():
        raise RuntimeError("Sink ownership directory must exist and cannot be a symlink")
    fd = os.open(directory / ".ownership.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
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
) -> tuple[Path, ...]:
    """Move proven-dead active markers into an audit archive under a shared lock.

    PID death only proves process termination; independent target I/O settlement
    remains the operator's responsibility. Both attestations are mandatory.
    """
    if (
        not confirm_target_fenced
        or not confirm_no_inflight_io
        or not _TICKET.fullmatch(ticket)
    ):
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

    runtime = SinkRuntime
    with _exclusive_directory(directory):
        boot_id, namespace = runtime._host_identity()
        if not boot_id or not namespace:
            raise RuntimeError("local process identity is not verifiable")
        candidates: list[tuple[Path, dict[str, object]]] = []
        for path in sorted(directory.glob("*.owner")):
            record = runtime._read_fence(path)
            if record.get("service_id") != service_id or record.get("role") != role:
                continue
            candidates.append((path, record))
        if not candidates:
            raise RuntimeError("matching Sink owner evidence not found")
        for path, record in candidates:
            if (
                record.get("version") != 1
                or record.get("phase") != "active"
                or record.get("token") != expected_token
                or record.get("config_hash") != expected_config_hash
                or record.get("boot_id") != boot_id
                or record.get("pid_namespace") != namespace
                or not runtime._pid_has_exited(
                    record.get("owner_pid"), record.get("owner_start")
                )
                or not runtime._pid_has_exited(
                    record.get("worker_pid"), record.get("worker_start")
                )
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
            "paths": [path.name for path, _ in candidates],
        }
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
    )
    for path in archived:
        print(f"RECOVERED_ARCHIVE={path}")


if __name__ == "__main__":
    main()
