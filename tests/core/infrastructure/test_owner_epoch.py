"""Owner epoch validation must refuse stale, pending or unreachable authorities."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.infrastructure.owner_epoch import (
    OwnerEpochError,
    OwnerEpochGuard,
    OwnerEpochSpec,
    runtime_owner_spec,
)

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.safety]


def _spec() -> OwnerEpochSpec:
    return OwnerEpochSpec(
        "storage-main", "host-a", "authority-a", 3,
        "tls://owner-nats:4222", "windhub_owners", Path("/tmp/dummy.creds"),
    )


class Store:
    def __init__(self, *, owner: str = "host-a", pending: str = "", revision: int = 3):
        self.owner, self.pending, self.revision = owner, pending, revision

    async def get(self, key: str) -> object:
        assert key == "storage-main"
        return SimpleNamespace(
            value=json.dumps(
                {
                    "format": 1,
                    "authority_id": "authority-a",
                    "active_owner": self.owner,
                    "pending_owner": self.pending,
                    "pending_ticket": "ticket" if self.pending else "",
                }
            ).encode(),
            revision=self.revision,
        )


@pytest.mark.asyncio
async def test_active_owner_with_current_revision_may_continue() -> None:
    guard = OwnerEpochGuard(_spec(), store=Store())
    await guard.open()
    await guard.require()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("owner", "pending", "revision"),
    [
        ("host-b", "", 3),
        ("host-a", "host-b", 3),
        ("host-a", "", 4),
    ],
)
async def test_stale_pending_or_changed_epoch_refuses_io(
    owner: str, pending: str, revision: int,
) -> None:
    guard = OwnerEpochGuard(_spec(), store=Store(owner=owner, pending=pending, revision=revision))
    with pytest.raises(OwnerEpochError, match="cannot perform physical I/O"):
        await guard.open()


def test_partial_fenced_configuration_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WIND_HUB_FENCED_OWNER", "1")
    with pytest.raises(OwnerEpochError, match="missing or invalid"):
        runtime_owner_spec("storage-main")


def test_unconfigured_legacy_runtime_has_no_fabricated_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("WIND_HUB_FENCED_OWNER", raising=False)
    assert runtime_owner_spec("storage-main") is None
