"""Collector task control: cancelling the RPC must not cancel the owned mutation."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from typing import Any

import pytest

from collector.application.task_control import CollectorTaskControl

pytestmark = pytest.mark.unit


async def test_cancel_of_set_desired_keeps_owned_operation_alive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Placeholder collaborators: the owned mutation is replaced below, so the
    # test isolates the shield/ownership semantics introduced by the fix.
    control = CollectorTaskControl(object(), object(), object(), lambda _path: {})
    gate = asyncio.Event()
    completed = asyncio.Event()

    async def slow_owned(task_id: str, desired_state: str, *, expected_revision: str) -> Any:
        await gate.wait()
        completed.set()
        return "APPLIED"

    monkeypatch.setattr(control, "_set_desired_owned", slow_owned)
    caller = asyncio.create_task(control.set_desired("t", "START", expected_revision="rev"))
    await asyncio.sleep(0.05)
    caller.cancel()
    with suppress(asyncio.CancelledError):
        await caller
    # The durable mutation was shielded: it still completes after the RPC is gone.
    gate.set()
    await asyncio.wait_for(completed.wait(), timeout=2.0)
    assert completed.is_set()
