"""Real NATS evidence for Collector fixed-window metrics publication.

Design 8.8.3 requires the fixed-window metrics publish to carry a real
collector_id, boot_id, window bounds and a schema version over a farm-scoped
subject. These cases drive the production CollectorMetricsPublisher against a
real NATS server and decode the actual wire payload, so the claim rests on a
delivered message rather than on a stub.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

import nats
import pytest

from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.outbound.metrics_publisher import (
    CollectorMetricsPublisher,
)
from tests.support.process import free_port
from tests.support.wait import wait_tcp_port

pytestmark = [pytest.mark.cross_module, pytest.mark.real_service, pytest.mark.docker]


@pytest.fixture
async def nats_url() -> AsyncIterator[str]:
    try:
        subprocess.run(["docker", "version"], capture_output=True, check=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as exc:
        pytest.skip(f"real NATS metrics integration requires Docker: {exc}")
    port = free_port()
    name = f"windhub-nats-{uuid.uuid4().hex[:12]}"
    try:
        subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                name,
                "-p",
                f"127.0.0.1:{port}:4222",
                "nats:2.10-alpine",
                "-js",
            ],
            capture_output=True,
            check=True,
            timeout=60,
        )
        await wait_tcp_port("127.0.0.1", port, timeout=15.0)
        yield f"nats://127.0.0.1:{port}"
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30, check=False)


async def _collect_message(
    url: str, subject: str, *, timeout: float = 20.0
) -> tuple[str, dict[str, Any]]:
    client = await nats.connect(servers=[url])
    inbox: asyncio.Queue[tuple[str, dict[str, Any]]] = asyncio.Queue()

    async def _handler(message: Any) -> None:
        await inbox.put((message.subject, json.loads(message.data.decode())))

    subscription = await client.subscribe(subject, cb=_handler)
    try:
        return await asyncio.wait_for(inbox.get(), timeout=timeout)
    finally:
        await subscription.unsubscribe()
        await client.close()


def _window_covering_now(period: int = 60) -> tuple[int, int]:
    """Return the fixed UTC window that contains the increments just observed."""
    end = (int(time.time()) // period + 1) * period
    return end - period, end


@pytest.mark.asyncio
async def test_fixed_window_metrics_message_is_delivered_over_real_nats(
    nats_url: str,
) -> None:
    """A real NATS delivery carries every fixed-window field design 8.8.3 names."""
    telemetry = CollectorTelemetry(
        windows_seconds=(60,),
        publish_interval_s=0.2,
        max_staleness_s=300.0,
        pending_capacity=120,
        event_limit=100,
        enabled=True,
    )
    telemetry.increment("collector.poll.executions", 10)
    telemetry.increment("collector.poll.success", 8)

    publisher = CollectorMetricsPublisher(
        servers=[nats_url],
        collector_id="collector-rt",
        site_id="farm-a",
        telemetry=telemetry,
        delivery_mode="realtime",
    )
    subject = "windhub.metrics.farm-a.collector-rt"
    delivery = asyncio.create_task(_collect_message(nats_url, subject))
    await publisher.start()
    try:
        start, end = _window_covering_now()
        publisher._enqueue(end, end - start)
        publisher.refresh()
        delivered_subject, payload = await delivery
    finally:
        await publisher.stop()

    assert delivered_subject == subject
    assert payload["schema_version"] == 1
    assert payload["collector_id"] == "collector-rt"
    assert payload["site_id"] == "farm-a"
    assert payload["boot_id"] == publisher.boot_id
    assert len(payload["boot_id"]) == 32
    assert payload["delivery_mode"] == "realtime"

    start = payload["window_start_epoch_s"]
    end = payload["window_end_epoch_s"]
    assert end - start == 60
    assert start % 60 == 0
    assert end % 60 == 0
    assert payload["window_id"] == f"{publisher.boot_id}:{start}:{end}"

    # Raw observed counters only; no averaged percentile, no fabricated zero.
    assert payload["counters"]["collector.poll.executions"] >= 10
    assert payload["counters"]["collector.poll.success"] >= 8
    assert "p95" not in json.dumps(payload).lower()
    assert payload["denominators"].get("collector.poll.executions", 0) >= 10
    assert payload["numerators"].get("collector.poll.success", 0) >= 8
    # Realtime must not claim a JetStream PubAck numerator.
    assert "collector.publisher.pubacked" not in payload["numerators"]


@pytest.mark.asyncio
async def test_pending_capacity_drops_oldest_and_counts(nats_url: str) -> None:
    """The pending bound is real: overflow drops oldest and records the drop."""
    telemetry = CollectorTelemetry(
        windows_seconds=(60,), pending_capacity=2, publish_interval_s=30.0, enabled=True
    )
    telemetry.increment("collector.poll.executions", 1)
    publisher = CollectorMetricsPublisher(
        servers=[nats_url],
        collector_id="collector-rt",
        site_id="farm-a",
        telemetry=telemetry,
        delivery_mode="realtime",
    )
    start, end = _window_covering_now()
    for _ in range(5):
        publisher._enqueue(end, end - start)
    assert publisher.pending_count == 2
    assert telemetry.metrics().get("collector.metrics.pending_dropped", 0) == 3


@pytest.mark.asyncio
async def test_farm_change_pins_the_subject_at_enqueue(nats_url: str) -> None:
    """A pending window must not be replayed under a new farm subject."""
    telemetry = CollectorTelemetry(windows_seconds=(60,), pending_capacity=8, enabled=True)
    telemetry.increment("collector.poll.executions", 1)
    publisher = CollectorMetricsPublisher(
        servers=[nats_url],
        collector_id="collector-rt",
        site_id="farm-a",
        telemetry=telemetry,
        delivery_mode="realtime",
    )
    start, end = _window_covering_now()
    publisher._enqueue(end, end - start)
    publisher.update_site("farm-b")
    publisher._enqueue(end, end - start)

    subjects = {entry[1] for entry in publisher._pending}
    assert subjects == {
        "windhub.metrics.farm-a.collector-rt",
        "windhub.metrics.farm-b.collector-rt",
    }


@pytest.mark.asyncio
async def test_disabled_metrics_publishes_nothing(nats_url: str) -> None:
    telemetry = CollectorTelemetry(windows_seconds=(60,), enabled=False)
    telemetry.increment("collector.poll.executions", 1)
    publisher = CollectorMetricsPublisher(
        servers=[nats_url],
        collector_id="collector-rt",
        site_id="farm-a",
        telemetry=telemetry,
        delivery_mode="realtime",
    )
    publisher._collect()
    assert publisher.pending_count == 0
