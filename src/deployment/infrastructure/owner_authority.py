"""Cross-host candidate-owner registry on a dedicated NATS JetStream KV bucket.

This registry uses broker-side compare-and-swap revisions; it never treats
process liveness, timeout or local locks as a physical writer fence. Only a
privileged deployment operator can mutate the bucket. The data plane may read
the authority but must never possess credentials permitting its mutation.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

_NAME = re.compile(r"[A-Za-z0-9_-]{1,128}")


class OwnerAuthorityError(RuntimeError):
    """Owner state is missing, corrupt, raced or otherwise not authoritative."""


class PhysicalFenceVerifier(Protocol):
    async def verify(self, reservation: OwnerReservation) -> None:
        """Raise when any old-owner write or host isolation remains unproven."""
        ...


class KV(Protocol):
    async def get(self, key: str) -> Any: ...
    async def create(self, key: str, value: bytes) -> int: ...
    async def update(self, key: str, value: bytes, last: int) -> int: ...


@dataclass(frozen=True, slots=True)
class OwnerSnapshot:
    service_id: str
    authority_id: str
    active_owner: str
    pending_owner: str
    pending_ticket: str
    revision: int


@dataclass(frozen=True, slots=True)
class OwnerReservation:
    service_id: str
    authority_id: str
    previous_owner: str
    next_owner: str
    ticket: str
    revision: int


def _identity(name: str) -> str:
    if not isinstance(name, str) or _NAME.fullmatch(name) is None:
        raise OwnerAuthorityError("invalid owner authority identity")
    return name


def _encode(
    authority_id: str, active: str, pending: str = "", ticket: str = "",
) -> bytes:
    return json.dumps(
        {
            "format": 1,
            "authority_id": authority_id,
            "active_owner": active,
            "pending_owner": pending,
            "pending_ticket": ticket,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _valid_ticket(value: str) -> bool:
    try:
        return uuid.UUID(value).version == 4
    except (ValueError, AttributeError):
        return False


class OwnerAuthority:
    """Atomic pending/active transitions with no TTL, implicit takeover or local clocks."""

    def __init__(self, store: KV, *, authority_id: str) -> None:
        self._store = store
        self._authority_id = _identity(authority_id)

    async def initialize_empty(self, service_id: str) -> int:
        """Explicit one-time provisioning; cannot overwrite an existing history."""
        service_id = _identity(service_id)
        try:
            revision = await self._store.create(service_id, _encode(self._authority_id, ""))
        except Exception as exc:
            raise OwnerAuthorityError("owner authority key already exists or is unavailable") from exc
        if type(revision) is not int or revision <= 0:
            raise OwnerAuthorityError("owner authority did not confirm a durable revision")
        return revision

    async def snapshot(self, service_id: str) -> OwnerSnapshot:
        service_id = _identity(service_id)
        try:
            entry = await self._store.get(service_id)
            data = json.loads(entry.value)
            revision = entry.revision
        except Exception as exc:
            raise OwnerAuthorityError("owner authority state is not readable") from exc
        if (
            not isinstance(data, dict)
            or set(data) != {
                "format", "authority_id", "active_owner", "pending_owner", "pending_ticket"
            }
            or data["format"] != 1
            or data["authority_id"] != self._authority_id
            or type(revision) is not int
            or revision <= 0
        ):
            raise OwnerAuthorityError("owner authority state or generation is invalid")
        active = data["active_owner"]
        pending = data["pending_owner"]
        ticket = data["pending_ticket"]
        if (
            any(not isinstance(name, str) for name in (active, pending, ticket))
            or any(name and _NAME.fullmatch(name) is None for name in (active, pending))
            or (pending == "") != (ticket == "")
            or (ticket and not _valid_ticket(ticket))
        ):
            raise OwnerAuthorityError("owner authority contains an invalid owner transition")
        return OwnerSnapshot(
            service_id,
            self._authority_id,
            active,
            pending,
            ticket,
            revision,
        )

    async def reserve(
        self, *, service_id: str, previous_owner: str, next_owner: str
    ) -> OwnerReservation:
        """Reserve a successor; the current owner remains active until physical fencing."""
        service_id = _identity(service_id)
        if previous_owner:
            _identity(previous_owner)
        next_owner = _identity(next_owner)
        if previous_owner == next_owner:
            raise OwnerAuthorityError("a candidate must differ from the current owner")
        current = await self.snapshot(service_id)
        if current.pending_owner or current.active_owner != previous_owner:
            raise OwnerAuthorityError("another cutover is pending or owner identity changed")
        ticket = str(uuid.uuid4())
        try:
            revision = await self._store.update(
                service_id,
                _encode(self._authority_id, previous_owner, next_owner, ticket),
                last=current.revision,
            )
        except Exception as exc:
            raise OwnerAuthorityError("owner reservation lost its broker-side CAS") from exc
        if type(revision) is not int or revision <= current.revision:
            raise OwnerAuthorityError("owner authority revision is not monotonic")
        return OwnerReservation(
            service_id, self._authority_id, previous_owner, next_owner, ticket, revision
        )

    async def abort(self, reservation: OwnerReservation) -> int:
        """Cancel a pending transition; never reactivate an already-revoked old writer."""
        current = await self._matching(reservation)
        try:
            return await self._store.update(
                reservation.service_id,
                _encode(self._authority_id, current.active_owner),
                last=current.revision,
            )
        except Exception as exc:
            raise OwnerAuthorityError("owner abort raced a concurrent transition") from exc

    async def _matching(self, reservation: OwnerReservation) -> OwnerSnapshot:
        if reservation.authority_id != self._authority_id:
            raise OwnerAuthorityError("reservation belongs to a different authority")
        current = await self.snapshot(reservation.service_id)
        if (
            current.revision != reservation.revision
            or current.active_owner != reservation.previous_owner
            or current.pending_owner != reservation.next_owner
            or current.pending_ticket != reservation.ticket
        ):
            raise OwnerAuthorityError("reservation is stale or does not match the authority")
        return current

    async def activate_after_physical_fence(
        self, reservation: OwnerReservation, *, verifier: PhysicalFenceVerifier
    ) -> int:
        """Commit only after a trusted operator executes independent physical probes.

        The verifier is a privileged in-process adapter, never client-supplied
        flags. Failed or unavailable proof leaves the pending state unchanged.
        """
        await self._matching(reservation)
        try:
            await verifier.verify(reservation)
        except Exception as exc:
            raise OwnerAuthorityError("physical old-owner fencing evidence is incomplete") from exc
        current = await self._matching(reservation)
        try:
            revision = await self._store.update(
                reservation.service_id,
                _encode(self._authority_id, reservation.next_owner),
                last=current.revision,
            )
        except Exception as exc:
            raise OwnerAuthorityError("owner activation lost its broker-side CAS") from exc
        if type(revision) is not int or revision <= current.revision:
            raise OwnerAuthorityError("owner activation revision is not monotonic")
        return revision
