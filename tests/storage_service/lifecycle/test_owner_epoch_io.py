"""Unit proof: stale owner blocks Storage DDL and writes before native SQL."""

from __future__ import annotations

import pytest

from core.infrastructure.owner_epoch import OwnerEpochError
from storage_service.infrastructure.adapters.outbound.tdengine_backend import TDengineBackend

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]


class RejectingAuthority:
    calls = 0

    async def require(self) -> None:
        self.calls += 1
        raise OwnerEpochError("old Storage owner")


@pytest.mark.asyncio
async def test_old_owner_cannot_submit_native_stmt2() -> None:
    backend = object.__new__(TDengineBackend)
    guard = RejectingAuthority()
    backend._owner_guard = guard
    with pytest.raises(OwnerEpochError, match="old Storage owner"):
        await backend.insert_wide_batch(object(), [object()])
    assert guard.calls == 1


@pytest.mark.asyncio
async def test_old_owner_cannot_create_or_verify_native_tables() -> None:
    backend = object.__new__(TDengineBackend)
    guard = RejectingAuthority()
    backend._owner_guard = guard
    with pytest.raises(OwnerEpochError, match="old Storage owner"):
        await backend.ensure_wide_table(
            object(), wind_farm_id="farm-a", device_id="wtg-01", device_type="wtg"
        )
    assert guard.calls == 1
