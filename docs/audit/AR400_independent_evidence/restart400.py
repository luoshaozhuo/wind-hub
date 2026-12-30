"""在停机库副本和独立 JetStream 中模拟 ACK 后、标记前退出，验证同身份重放。"""

import asyncio
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import nats

from commander.application.audit import AuditDelivery
from commander.infrastructure.adapters.outbound.nats_audit import NatsAuditTransport
from commander.infrastructure.persistence.event_repository import EventRepository


async def main():
    db = Path(sys.argv[1])
    server = "nats://ar400replay:4222"
    nc = await nats.connect(server)
    js = nc.jetstream()
    name = "COMMAND_AUDIT"
    subject = "windhub.commander.audit"
    await js.add_stream(name=name, subjects=[subject])
    repo = EventRepository(db)
    sample = repo.pending_events(100)
    if not sample:
        print("empty")
        repo.close()
        await nc.close()
        return
    key = sample[0]["event_id"]
    first = NatsAuditTransport([server], stream=name, subject=subject)
    await first.publish(sample[0])
    await first.close()
    repo.close()
    transport = NatsAuditTransport([server], stream=name, subject=subject)
    with ThreadPoolExecutor(max_workers=1) as writer:
        repo = writer.submit(EventRepository, db).result()
        assert writer.submit(repo.pending_events, 1).result()[0]["event_id"] == key
        service = AuditDelivery(repo, transport, writer)
        service.start()
        async with asyncio.timeout(60):
            while service.published < len(sample):
                await asyncio.sleep(0.05)
        clean = await service.stop(timeout=5.0)
        print("published", service.published, "failures", service.failures, "drained", clean)
        if service.operational:
            await asyncio.sleep(2)
        assert not service.operational
        remaining = writer.submit(repo.pending_events, 100).result()
        print("still_pending", len(remaining))
        assert key not in {r["event_id"] for r in remaining}
        writer.submit(repo.close).result()
    await transport.close()
    state = (await js.stream_info(name)).state
    print("settled_count", service.published, "delta", state.messages - service.published)
    ids = [
        json.loads((await js.get_msg(name, seq=i)).data)["event_id"]
        for i in range(1, state.messages + 1)
    ]
    print(
        "unique_stream",
        len(set(ids)),
        "js_total",
        state.messages,
        "prefix_order",
        ids[: len(sample)] == [r["event_id"] for r in sample],
    )
    assert len(set(ids)) == len(ids) == service.published and ids[0] == key
    await nc.close()


asyncio.run(main())
