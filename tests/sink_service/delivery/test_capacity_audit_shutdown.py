"""Reliable Sink shutdown retains unsettled native work and closes owned resources."""

from __future__ import annotations

import asyncio
from typing import Any, cast
from unittest.mock import Mock

import pytest

from sink_service.application.reliable_engine import ReliableDeliveryEngine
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
    runtime = object.__new__(CurrentReliableDeliveryRuntime)
    ReliableDeliveryEngine.__init__(runtime, runtime)
    adapter = _Adapter()
    client = _Client()
    runtime._stop = asyncio.Event()
    runtime._wake = asyncio.Event()
    runtime.buffer = Mock()
    runtime.buffer.budget.drain_ms = 1000
    runtime._task = None
    runtime._adapter = cast(Any, adapter)
    runtime._client = cast(Any, client)
    runtime._subscription = Mock()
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
    """外部取消不是原生 Kafka Future 终局的证明（Sink 设计图 4-5）。

    stop() 吸收调用方取消并继续排空未决工作：取消既不得提前 ACK/关闭
    Broker 资源，也不得放弃排空绕过未决 I/O；排空完成后资源才安全收敛。
    """
    runtime, adapter, client = _runtime()
    finished = asyncio.Event()

    async def pending() -> None:
        await finished.wait()

    worker = asyncio.create_task(pending())
    runtime._task = worker
    shutdown = asyncio.create_task(runtime.stop())
    await asyncio.sleep(0)
    shutdown.cancel()
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    # 取消被吸收：shutdown 仍持有未决所有权，资源零关闭、工作零 ACK。
    assert not shutdown.done()
    assert not worker.done()
    assert not adapter.closed
    assert not client.closed

    finished.set()
    await worker
    # 排空完成后 stop() 正常结束（不再传播 CancelledError），资源安全收敛。
    await shutdown
    assert adapter.closed
    assert client.closed
