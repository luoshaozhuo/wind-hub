"""Read-only runtime gate for a broker-authorized physical owner epoch.

NATS JetStream KV is coordination evidence. Physical broker/database ACLs
remain mandatory: no check-before-write alone is a physical writer fence.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import stat
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any

_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


class OwnerEpochError(RuntimeError):
    """A business process cannot prove its active authorized owner epoch."""


@dataclass(frozen=True, slots=True)
class OwnerEpochSpec:
    service_id: str
    owner_id: str
    authority_id: str
    revision: int
    nats_url: str
    nats_bucket: str
    nats_creds: Path


def runtime_owner_spec(service_id: str) -> OwnerEpochSpec | None:
    """A fenced process must declare the entire identity; partial settings reject."""
    enabled = os.environ.get("WIND_HUB_FENCED_OWNER", "")
    if not enabled:
        return None
    if enabled != "1":
        raise OwnerEpochError("invalid fenced-owner mode")
    values = [
        os.environ.get(name, "")
        for name in (
            "WIND_HUB_OWNER_ID",
            "WIND_HUB_OWNER_AUTHORITY_ID",
            "WIND_HUB_OWNER_REVISION",
            "WIND_HUB_OWNER_NATS_URL",
            "WIND_HUB_OWNER_NATS_BUCKET",
            "WIND_HUB_OWNER_NATS_CREDS",
        )
    ]
    owner, authority, revision, url, bucket, creds_name = values
    if (
        not _ID.fullmatch(service_id)
        or not _ID.fullmatch(owner)
        or not _ID.fullmatch(authority)
        or not _ID.fullmatch(bucket)
        or not revision.isdecimal()
        or not 0 < int(revision) < 2**63
        or not url.startswith("tls://")
    ):
        raise OwnerEpochError("fenced owner configuration is missing or invalid")
    creds = Path(creds_name)
    if (
        not creds.is_absolute()
        or creds.is_symlink()
        or not creds.is_file()
        or stat.S_IMODE(creds.stat().st_mode) & 0o077
    ):
        raise OwnerEpochError("fenced owner credentials must be private and regular")
    return OwnerEpochSpec(service_id, owner, authority, int(revision), url, bucket, creds)


class OwnerEpochGuard:
    """Fail closed at process startup and before every selected output operation."""

    def __init__(self, spec: OwnerEpochSpec, *, store: Any = None) -> None:
        self._spec = spec
        self._store = store
        self._connection: Any = None

    async def open(self) -> None:
        if self._store is None:
            nats = import_module("nats")
            try:
                connection = await nats.connect(
                    servers=[self._spec.nats_url],
                    user_credentials=str(self._spec.nats_creds),
                    connect_timeout=5,
                    max_reconnect_attempts=0,
                )
                self._connection = connection
                self._store = await connection.jetstream().key_value(
                    self._spec.nats_bucket
                )
            except Exception as exc:
                await self.close()
                raise OwnerEpochError("fenced owner authority unavailable") from exc
        try:
            await self.require()
        except BaseException:
            await self.close()
            raise

    async def require(self) -> None:
        if self._store is None:
            raise OwnerEpochError("fenced owner authority is not connected")
        try:
            async with asyncio.timeout(5):
                entry = await self._store.get(self._spec.service_id)
            document = json.loads(entry.value)
            revision = entry.revision
        except Exception as exc:
            raise OwnerEpochError("fenced owner state is not readable") from exc
        if (
            not isinstance(document, dict)
            or set(document) != {
                "format", "authority_id", "active_owner", "pending_owner", "pending_ticket"
            }
            or document["format"] != 1
            or document["authority_id"] != self._spec.authority_id
            or document["active_owner"] != self._spec.owner_id
            or document["pending_owner"] != ""
            or document["pending_ticket"] != ""
            or type(revision) is not int
            or revision != self._spec.revision
        ):
            raise OwnerEpochError("old or unactivated owner cannot perform physical I/O")

    async def close(self) -> None:
        self._store = None
        connection = self._connection
        self._connection = None
        if connection is not None:
            await connection.close()
