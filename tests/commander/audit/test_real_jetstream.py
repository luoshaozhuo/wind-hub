"""验证真实 JetStream 的审计确认与跨连接重复投递。"""

import json
from contextlib import AsyncExitStack
from uuid import uuid4

import nats
import pytest

from commander.infrastructure.adapters.outbound.nats_audit import NatsAuditTransport

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.real_service]


@pytest.mark.asyncio
async def test_commander_audit_replay_has_one_persisted_event(nats_service: str) -> None:
    stream = "AUDIT_" + uuid4().hex
    subject = "test.audit." + uuid4().hex
    event = {"event_id": uuid4().hex, "event_type": "IO_SETTLED", "attempts": 1}
    async with AsyncExitStack() as cleanup:
        observer = await nats.connect(nats_service, max_reconnect_attempts=0)
        cleanup.push_async_callback(observer.close)
        js = observer.jetstream()
        await js.add_stream(name=stream, subjects=[subject])
        cleanup.push_async_callback(js.delete_stream, stream)
        for attempt in (1, 2):
            transport = NatsAuditTransport([nats_service], stream=stream, subject=subject)
            try:
                await transport.publish({**event, "attempts": attempt})
            finally:
                await transport.close()
            assert (await js.stream_info(stream)).state.messages == 1
        stored = await js.get_msg(stream, seq=1)
        assert stored.subject == subject
        assert json.loads(stored.data) == {
            "event_id": event["event_id"],
            "event_type": "IO_SETTLED",
        }
        wrong = NatsAuditTransport([nats_service], stream=stream + "_WRONG", subject=subject)
        try:
            with pytest.raises(RuntimeError, match="unexpected stream"):
                await wrong.publish({**event, "event_id": uuid4().hex})
        finally:
            await wrong.close()
