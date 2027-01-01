"""Real NATS/JetStream integration for the current Collector publication contract.

Sink's physical delivery/ACK ownership is verified separately by current E2E.
This suite uses no deleted Configuration repository or Sink fake fixture.
"""

from __future__ import annotations

import subprocess
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import nats
import pytest

from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from contracts import acquisition_frame as frame
from core.application import ProtocolSample
from tests.support.process import free_port
from tests.support.semantic_identity import (
    synthetic_device_config_id,
    synthetic_point_table_id,
)
from tests.support.wait import wait_tcp_port

pytestmark = [pytest.mark.module, pytest.mark.real_service, pytest.mark.docker]


@pytest.fixture
async def nats_url() -> AsyncIterator[str]:
    import os

    if external := os.environ.get("WIND_HUB_TEST_NATS"):
        yield external
        return
    try:
        subprocess.run(
            ["docker", "version"],
            capture_output=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        pytest.skip(f"real NATS integration requires Docker: {exc}")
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
        subprocess.run(
            ["docker", "rm", "-f", name],
            capture_output=True,
            timeout=30,
            check=False,
        )


def _sample(point: str) -> ProtocolSample:
    return ProtocolSample(
        point_id=point,
        value=1,
        timestamp=datetime.now(UTC),
    )


async def _publish(
    publisher: CollectorPublisher,
    device_id: str,
    point: str,
) -> None:
    now = datetime.now(UTC)
    await publisher.publish(
        device_id,
        (_sample(point),),
        device_type="wtg",
        point_table_id=synthetic_point_table_id("point-table-wtg"),
        task_id="task-wtg",
        device_config_id=synthetic_device_config_id(f"device-{device_id}"),
        sample_time=now,
        expected_point_ids=(point,),
    )


@pytest.mark.asyncio
async def test_realtime_preserves_one_message_per_source_cycle(
    nats_url: str,
) -> None:
    client = await nats.connect(servers=[nats_url])
    subject = "wh.hist.batch.task-wtg.wtg-01"
    subscription = await client.subscribe(subject.replace("wh.hist.", "wh.live."))
    publisher = CollectorPublisher(
        servers=[nats_url],
        site_id="farm-a",
        collector_id="collector-1",
        delivery="realtime",
        capacity=16,
    )
    try:
        await publisher.start()
        for number in range(3):
            await _publish(publisher, "wtg-01", f"p{number}")
        await publisher.stop()
        messages = [await subscription.next_msg(timeout=5.0) for _ in range(3)]
        batch_ids = {
            frame.decode(
                subject,
                msg.data,
                frame.Layout(
                    "wtg",
                    synthetic_device_config_id("device-wtg-01"),
                    synthetic_point_table_id("point-table-wtg"),
                    (f"p{i}",),
                    farm="farm-a",
                    collector="collector-1",
                ),
                mode="realtime",
                max_samples=500,
                max_bytes=1048576,
            ).batch_id
            for i, msg in enumerate(messages)
        }
        assert len(batch_ids) == 3
    finally:
        await publisher.stop()
        await client.drain()


@pytest.mark.asyncio
async def test_reliable_source_puback_is_observed_in_real_jetstream(
    nats_url: str,
) -> None:
    client = await nats.connect(servers=[nats_url])
    stream = f"WH_{uuid.uuid4().hex[:10].upper()}"
    js = client.jetstream()
    await js.add_stream(name=stream, subjects=["wh.hist.batch.task-wtg.wtg-02"])
    subject = "wh.hist.batch.task-wtg.wtg-02"
    publisher = CollectorPublisher(
        servers=[nats_url],
        site_id="farm-a",
        collector_id="collector-1",
        delivery="reliable",
        stream=stream,
        capacity=16,
    )
    try:
        await publisher.start()
        await _publish(publisher, "wtg-02", "p1")
        await publisher.stop()
        assert publisher.pubacked == 1

        subscriber = await js.pull_subscribe(subject, stream=stream)
        items = await subscriber.fetch(1, timeout=5)
        assert len(items) == 1
        parsed = frame.decode(
            subject,
            items[0].data,
            frame.Layout(
                "wtg",
                synthetic_device_config_id("device-wtg-02"),
                synthetic_point_table_id("point-table-wtg"),
                ("p1",),
                farm="farm-a",
                collector="collector-1",
            ),
            mode="reliable",
            max_samples=500,
            max_bytes=1048576,
        )
        assert parsed.device_id == "wtg-02"
        assert parsed.samples[0].point_id == "p1"
        await items[0].ack()
    finally:
        await publisher.stop()
        await js.delete_stream(stream)
        await client.drain()


@pytest.mark.asyncio
async def test_jetstream_message_identity_deduplicates_real_publication(
    nats_url: str,
) -> None:
    client = await nats.connect(servers=[nats_url])
    js = client.jetstream()
    stream = f"WH_{uuid.uuid4().hex[:10].upper()}"
    await js.add_stream(name=stream, subjects=["wh.hist.batch.task-wtg.wtg-03"])
    subject = "wh.hist.batch.task-wtg.wtg-03"
    try:
        first = await js.publish(
            subject,
            b"dedup-message",
            headers={"Nats-Msg-Id": "fixed-id"},
        )
        second = await js.publish(
            subject,
            b"dedup-message",
            headers={"Nats-Msg-Id": "fixed-id"},
        )
        assert not first.duplicate
        assert second.duplicate
        info = await js.stream_info(stream)
        assert info.state.messages == 1
    finally:
        await js.delete_stream(stream)
        await client.drain()
