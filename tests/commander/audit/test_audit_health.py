"""Commander audit delivery degrades on consecutive failures and recovers."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest

from commander.application.audit import AuditDelivery

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


class _Journal:
    def __init__(self) -> None:
        self.published: set[str] = set()
        self.failed: list[str] = []

    def pending_events(self, limit: int = 100) -> tuple[dict[str, Any], ...]:
        return ({"event_id": "evt-1", "payload": "x"},)

    def mark_published(self, event_id: str) -> None:
        self.published.add(event_id)

    def record_publish_failure(self, event_id: str) -> None:
        self.failed.append(event_id)


class _Transport:
    def __init__(self) -> None:
        self.fail = True
        self.delivered: list[dict[str, Any]] = []

    async def publish(self, event: dict[str, Any]) -> None:
        if self.fail:
            raise RuntimeError("audit broker down")
        self.delivered.append(event)

    async def close(self) -> None:
        return None


async def _wait(predicate, *, timeout: float = 3.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition did not converge")


async def test_consecutive_failure_is_unhealthy_then_recovers() -> None:
    journal = _Journal()
    transport = _Transport()
    writer = ThreadPoolExecutor(max_workers=1)
    delivery = AuditDelivery(journal, transport, writer, retry_base=0.01, retry_max=0.02)
    delivery.start()
    try:
        await _wait(lambda: delivery._consecutive_failures > 0)  # noqa: SLF001
        assert delivery.healthy is False
        assert delivery.operational is True  # alive but retrying degraded

        transport.fail = False
        await _wait(lambda: delivery.healthy)
        assert delivery.published >= 1
        assert journal.published == {"evt-1"}
    finally:
        await delivery.stop()
        writer.shutdown(wait=True)
