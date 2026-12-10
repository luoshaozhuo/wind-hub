"""Kafka ACL revocation for an explicitly authenticated old data-plane owner.

Requires a broker authorizer and per-owner principal; it never grants a new
owner access and does not constitute a physical rejection probe by itself.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path

_PRINCIPAL = re.compile(r"[A-Za-z0-9_.-]{1,128}")
_TOPIC = re.compile(r"[A-Za-z0-9_.-]{1,249}")
_BOOTSTRAP = re.compile(r"[A-Za-z0-9_.-]+:[0-9]{1,5}")


class KafkaFenceError(RuntimeError):
    """Cannot prove Kafka broker-side authorization denies the old principal."""


@dataclass(frozen=True, slots=True)
class KafkaDenyResult:
    principal: str
    topics: tuple[str, ...]
    acl_denials_observed: int
    activation_authorized: bool = False


def deny_old_kafka_writer(
    *,
    kafka_acls: Path,
    admin_properties: Path,
    bootstrap: str,
    old_principal: str,
    topics: tuple[str, ...],
) -> KafkaDenyResult:
    """Install explicit DENY WRITE ACLs and read them back at the real Broker.

    An independent old-owner producer write must still be rejected before any
    cutover is authorized. Authentication/authorization must be configured on
    the target cluster, otherwise the Kafka CLI must return failure.
    """
    if not kafka_acls.is_absolute() or kafka_acls.is_symlink() or not kafka_acls.is_file():
        raise KafkaFenceError("Kafka ACL administrator executable must be a regular absolute path")
    if not os.access(kafka_acls, os.X_OK):
        raise KafkaFenceError("Kafka ACL administrator executable is not executable")
    if (
        admin_properties.is_symlink()
        or not admin_properties.is_file()
        or stat.S_IMODE(admin_properties.stat().st_mode) & 0o077
    ):
        raise KafkaFenceError("Kafka administrator credential file must be private")
    if _PRINCIPAL.fullmatch(old_principal) is None or old_principal == "ANONYMOUS":
        raise KafkaFenceError("old Kafka writer must use a distinct authenticated principal")
    if (
        not topics or len(set(topics)) != len(topics)
        or any(_TOPIC.fullmatch(topic) is None for topic in topics)
    ):
        raise KafkaFenceError("Kafka topics must be explicit and unique")
    if _BOOTSTRAP.fullmatch(bootstrap) is None:
        raise KafkaFenceError("invalid Kafka administrator endpoint")
    port = int(bootstrap.rsplit(":", 1)[-1])
    if not 1 <= port <= 65535:
        raise KafkaFenceError("invalid Kafka administrator port")
    base = [
        str(kafka_acls),
        "--bootstrap-server", bootstrap,
        "--command-config", str(admin_properties),
    ]
    for topic in topics:
        try:
            subprocess.run(
                [
                    *base, "--add", "--deny-principal", f"User:{old_principal}",
                    "--operation", "Write", "--topic", topic,
                ],
                check=True, timeout=30, capture_output=True, text=True,
            )
            result = subprocess.run(
                [*base, "--list", "--topic", topic],
                check=True, timeout=30, capture_output=True, text=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise KafkaFenceError("Kafka old-writer ACL denial could not be installed") from exc
        # Verify the broker reports a literal topic DENY, not merely a return
        # code or a similarly named principal.
        evidence = result.stdout.upper()
        expected = f"PRINCIPAL=USER:{old_principal.upper()}"
        if (
            expected not in evidence
            or "PERMISSIONTYPE=DENY" not in evidence
            or "OPERATION=WRITE" not in evidence
        ):
            raise KafkaFenceError("Kafka broker did not report old-writer WRITE DENY")
    return KafkaDenyResult(old_principal, topics, len(topics))
