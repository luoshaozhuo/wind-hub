"""Real NATS JetStream CAS concurrency across independent client connections."""

from __future__ import annotations

import asyncio
import uuid

import nats
import pytest

from deployment.infrastructure.owner_authority import (
    OwnerAuthority,
    OwnerAuthorityError,
)

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.concurrency,
    pytest.mark.safety,
]


@pytest.mark.asyncio
async def test_two_independent_nats_clients_cannot_reserve_one_owner(
    nats_service: str,
) -> None:
    """Use real JetStream broker-side CAS, not a process-local lock."""
    first = await nats.connect(servers=[nats_service])
    second = await nats.connect(servers=[nats_service])
    bucket = "owners_" + uuid.uuid4().hex[:12]
    try:
        kv_a = await first.jetstream().create_key_value(bucket=bucket, history=5)
        kv_b = await second.jetstream().key_value(bucket)
        auth_a = OwnerAuthority(kv_a, authority_id="real-cas-test")
        auth_b = OwnerAuthority(kv_b, authority_id="real-cas-test")
        await auth_a.initialize_empty("storage-main")

        async def reserve(auth: OwnerAuthority, host: str) -> object:
            try:
                return await auth.reserve(
                    service_id="storage-main", previous_owner="", next_owner=host
                )
            except OwnerAuthorityError:
                return None

        results = await asyncio.gather(
            reserve(auth_a, "host-a"), reserve(auth_b, "host-b")
        )
        assert sum(value is not None for value in results) == 1
        active = await auth_b.snapshot("storage-main")
        assert active.active_owner == ""
        assert active.pending_owner in {"host-a", "host-b"}
        assert active.revision > 1

        restarted = OwnerAuthority(kv_b, authority_id="real-cas-test")
        assert (await restarted.snapshot("storage-main")).pending_ticket
    finally:
        await second.close()
        await first.close()
