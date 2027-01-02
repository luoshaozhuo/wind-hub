"""协议浮点列和逐点路径必须生成相同的 Kafka 记录。"""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from contracts import acquisition_frame as frame
from sink_service.infrastructure.adapters.inbound.reliable_message import BoundedPull
from tests.sink_service.kafka.test_iec104_reliable_projection import _batch, _runtime, _table
from tests.support.frame import layout, route, wire

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.mark.parametrize("nullable", [False, True])
async def test_protocol_payload_parity(nullable: bool) -> None:
    source = _batch()
    samples = tuple(
        i.model_copy(
            update={
                "value": None if nullable and j == 0 else j + 0.25,
                "quality": "uncertain" if j == 1 else "good",
            }
        )
        for j, i in enumerate(source.samples)
    )
    batch = source.model_copy(update={"samples": samples})
    columns = frame.decode_columns(
        route(batch), wire(batch), layout(batch), mode="reliable", max_samples=3, max_bytes=10000
    )
    runtime = _runtime(_table())
    key = (batch.device_config_id, batch.point_table_id)
    binding = runtime._columns[key]
    runtime._columns[key] = replace(binding, types=dict.fromkeys(binding.names, "float32"))
    decoded = frame.materialize(columns)
    (expected,) = await runtime._encode_kafka_wide(decoded, decoded.samples)
    assert await runtime.encode_history(columns) == expected
    runtime._sources[key] = ("other", batch.device_type, batch.wind_farm_id)
    with pytest.raises(ValueError, match="identity"):
        await runtime.encode_history(columns)


async def test_first_delivery_after_pong() -> None:
    raw = SimpleNamespace(
        data=b"first",
        subject="s",
        headers={},
        reply="ack",
        ack=AsyncMock(),
        metadata=SimpleNamespace(num_pending=0, num_delivered=1, timestamp=None),
    )
    sub = SimpleNamespace(
        pending_msgs=0,
        next_msg=AsyncMock(side_effect=[TimeoutError(), raw]),
        unsubscribe=AsyncMock(),
    )
    client = Mock(
        is_connected=True,
        new_inbox=lambda: "i",
        subscribe=AsyncMock(return_value=sub),
        publish=AsyncMock(),
        flush=AsyncMock(),
    )
    (delivery,) = await BoundedPull(client, "s", "d", messages=1, size=4096, wait_ms=100).fetch()
    assert delivery.data == b"first"
    raw.ack.assert_not_awaited()
    sub.unsubscribe.assert_awaited_once()
