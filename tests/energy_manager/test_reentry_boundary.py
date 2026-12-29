"""隔离复测的切换顺序、固定槽边界与回执校验。"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Mapping
from unittest.mock import AsyncMock

import pytest

from contracts import energy_manager_pb2 as em
from tests.support.em_reentry import SwitchReceipt, switch_at_boundary


async def _switch(
    api: AsyncMock,
    slot: int,
    *,
    margin: int = 160_000_000,
    changes: Mapping[str, object] | None = None,
) -> SwitchReceipt:
    due = time.monotonic_ns() + margin
    begin = due - slot * 200_000_000 - 180_000_000
    row: dict[str, object] = {
        "generation": 1,
        "slot_index": 78 + slot - 1,
        "deadline_monotonic": due / 1e9,
        "decision": "SUBMITTED",
        "skipped_before": 0,
        "errors": [],
    }

    async def events() -> AsyncIterator[Mapping[str, object]]:
        yield dict(row, slot_index=78)
        yield dict(row, decision="SUBMITTING")
        api.SetControlEnabled.assert_not_called()
        yield {**row, **(changes or {})}

    return await switch_at_boundary(
        api,
        events(),
        metadata=(("authorization", "Bearer isolated"),),
        begin_ns=begin,
        first_due_ns=begin + 180_000_000,
        generation=1,
        first_slot=78,
        slot=slot,
        not_before_ns=begin + slot * 200_000_000,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("slot", [30, 60])
async def test_both_axes_after_previous_submission(slot: int) -> None:
    api = AsyncMock()

    def reply(
        request: em.SetControlEnabledRequest, **kwargs: object
    ) -> em.SetControlEnabledResponse:
        assert request.device_id == "WTG_SIM10" and request.scope == em.CONTROL_SCOPE_DEVICE
        assert request.channel == em.CONTROL_CHANNEL_BOTH and request.enabled == (slot == 60)
        assert kwargs["metadata"] == (("authorization", "Bearer isolated"),)
        response = em.SetControlEnabledResponse(
            request_id=request.request_id, accepted=True, effective_enabled=request.enabled
        )
        response.processed_at.GetCurrentTime()
        return response

    api.SetControlEnabled.side_effect = reply
    receipt = await _switch(api, slot)
    assert receipt.sent_ns <= receipt.returned_ns < receipt.due_ns
    api.SetControlEnabled.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid",
    [
        {"generation": 2},
        {"slot_index": 108},
        {"decision": "SUBMITTING"},
        {"decision": "SEND_ERROR"},
        {"skipped_before": 1},
        {"errors": ["state"]},
        {"deadline_monotonic": 0.0},
    ],
)
async def test_invalid_previous_slot_blocks_switch(invalid: dict[str, object]) -> None:
    api = AsyncMock()
    with pytest.raises(RuntimeError):
        await _switch(api, 30, changes=invalid)
    api.SetControlEnabled.assert_not_called()


@pytest.mark.asyncio
async def test_late_switch_is_not_retried() -> None:
    api = AsyncMock()
    with pytest.raises(TimeoutError):
        await _switch(api, 60, margin=-1)
    api.SetControlEnabled.assert_not_called()


@pytest.mark.asyncio
async def test_unconfirmed_switch_fails() -> None:
    api = AsyncMock()
    api.SetControlEnabled.return_value = em.SetControlEnabledResponse(accepted=False)
    with pytest.raises(RuntimeError, match="unconfirmed"):
        await _switch(api, 30)
    api.SetControlEnabled.assert_awaited_once()
