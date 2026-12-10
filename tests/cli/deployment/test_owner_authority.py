"""NATS JetStream revision CAS is the sole owner authority transition boundary."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from deployment.infrastructure.owner_authority import (
    OwnerAuthority,
    OwnerAuthorityError,
)

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]


@dataclass
class Entry:
    value: bytes
    revision: int


class KV:
    def __init__(self) -> None:
        self.data: dict[str, Entry] = {}
        self.seq = 0

    async def get(self, key: str) -> Entry:
        return self.data[key]

    async def create(self, key: str, value: bytes) -> int:
        if key in self.data:
            raise RuntimeError("already exists")
        self.seq += 1
        self.data[key] = Entry(value, self.seq)
        return self.seq

    async def update(self, key: str, value: bytes, last: int) -> int:
        if key not in self.data or self.data[key].revision != last:
            raise RuntimeError("stale NATS expected-last-subject-sequence")
        self.seq += 1
        self.data[key] = Entry(value, self.seq)
        return self.seq


@pytest.mark.asyncio
async def test_owner_reservation_requires_real_physical_barriers() -> None:
    kv = KV()
    authority = OwnerAuthority(kv, authority_id="production-authority")
    initial = await authority.initialize_empty("storage-main")
    claim = await authority.reserve(
        service_id="storage-main", previous_owner="", next_owner="host-a"
    )
    assert claim.revision > initial
    state = await authority.snapshot("storage-main")
    assert state.active_owner == ""
    assert state.pending_owner == "host-a"
    class Verifier:
        def __init__(self, *, allowed: bool) -> None:
            self.allowed = allowed

        async def verify(self, reservation: object) -> None:
            assert reservation == claim
            if not self.allowed:
                raise RuntimeError("old physical writer is still active")

    with pytest.raises(OwnerAuthorityError, match="physical"):
        await authority.activate_after_physical_fence(
            claim, verifier=Verifier(allowed=False)
        )
    assert (await authority.snapshot("storage-main")).active_owner == ""
    revision = await authority.activate_after_physical_fence(
        claim, verifier=Verifier(allowed=True)
    )
    assert revision > claim.revision
    assert (await authority.snapshot("storage-main")).active_owner == "host-a"


@pytest.mark.asyncio
async def test_second_host_cannot_reserve_same_service() -> None:
    kv = KV()
    authority = OwnerAuthority(kv, authority_id="production-authority")
    await authority.initialize_empty("storage-main")
    await authority.reserve(
        service_id="storage-main", previous_owner="", next_owner="host-a"
    )
    with pytest.raises(OwnerAuthorityError, match="pending"):
        await authority.reserve(
            service_id="storage-main", previous_owner="", next_owner="host-b"
        )


@pytest.mark.asyncio
async def test_stale_claim_and_wrong_authority_do_not_activate() -> None:
    kv = KV()
    authority = OwnerAuthority(kv, authority_id="production-authority")
    await authority.initialize_empty("storage-main")
    claim = await authority.reserve(
        service_id="storage-main", previous_owner="", next_owner="host-a"
    )
    await authority.abort(claim)

    class Verifier:
        async def verify(self, reservation: object) -> None:
            raise AssertionError("stale claims must not reach the physical verifier")

    with pytest.raises(OwnerAuthorityError, match="stale"):
        await authority.activate_after_physical_fence(
            claim, verifier=Verifier()
        )
    foreign = OwnerAuthority(kv, authority_id="different-authority")
    with pytest.raises(OwnerAuthorityError, match="invalid"):
        await foreign.snapshot("storage-main")


@pytest.mark.asyncio
async def test_no_recreation_or_wrong_generation_overwrites_a_service() -> None:
    kv = KV()
    authority = OwnerAuthority(kv, authority_id="production-authority")
    await authority.initialize_empty("sink-main")
    with pytest.raises(OwnerAuthorityError, match="already exists"):
        await authority.initialize_empty("sink-main")
    assert (await authority.snapshot("sink-main")).revision == 1


@pytest.mark.asyncio
async def test_physical_fence_reservation_survives_operator_restart() -> None:
    kv = KV()
    first = OwnerAuthority(kv, authority_id="production-authority")
    await first.initialize_empty("storage-main")
    claim = await first.reserve(
        service_id="storage-main", previous_owner="", next_owner="host-a"
    )
    restarted = OwnerAuthority(kv, authority_id="production-authority")
    assert (await restarted.snapshot("storage-main")).pending_ticket == claim.ticket
    assert (await restarted.snapshot("storage-main")).active_owner == ""
