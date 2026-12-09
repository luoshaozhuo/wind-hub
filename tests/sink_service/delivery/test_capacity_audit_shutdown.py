"""Reliable Sink shutdown retains unsettled native work and closes owned resources."""

from __future__ import annotations

import asyncio
from typing import Any, cast

import pytest

from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime

pytestmark = [pytest.mark.module, pytest.mark.reliability]


class _Adapter:
    def __init__(self) -> None:
        self.closed = False

    async def close(self) -> None:
        self.closed = True


class _Client:
    def __init__(self) -> None:
        self.closed = False

    async def close(self) -> None:
        self.closed = True


def _runtime() -> tuple[CurrentReliableDeliveryRuntime, _Adapter, _Client]:
    runtime = cast(CurrentReliableDeliveryRuntime, object.__new__(CurrentReliableDeliveryRuntime))
    adapter = _Adapter()
    client = _Client()
    runtime._stop = asyncio.Event()
    runtime._task = None
    runtime._adapter = cast(Any, adapter)
    runtime._client = cast(Any, client)
    runtime._subscription = object()
    return runtime, adapter, client


async def test_stop_waits_for_source_task_before_closing_broker_resources() -> None:
    runtime, adapter, client = _runtime()
    finished = asyncio.Event()

    async def pending() -> None:
        await finished.wait()

    runtime._task = asyncio.create_task(pending())
    shutdown = asyncio.create_task(runtime.stop())
    try:
        await asyncio.sleep(0)
        assert not shutdown.done()
        assert not adapter.closed
        assert not client.closed
        finished.set()
        await shutdown
        assert adapter.closed
        assert client.closed
        assert runtime._client is None
        assert runtime._subscription is None
    finally:
        finished.set()
        await asyncio.gather(shutdown, return_exceptions=True)


async def test_caller_cancel_does_not_ack_or_close_unsettled_work() -> None:
    runtime, adapter, client = _runtime()
    finished = asyncio.Event()

    async def pending() -> None:
        await finished.wait()

    worker = asyncio.create_task(pending())
    runtime._task = worker
    shutdown = asyncio.create_task(runtime.stop())
    await asyncio.sleep(0)
    shutdown.cancel()
    with pytest.raises(asyncio.CancelledError):
        await shutdown
    assert not worker.done()
    assert not adapter.closed
    assert not client.closed

    finished.set()
    await worker
    await runtime.stop()
    assert adapter.closed
    assert client.closed
