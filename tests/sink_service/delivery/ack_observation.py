"""从真实 JetStream 独立读取异步 ACK 水位。"""

import asyncio

from nats.js.api import ConsumerInfo
from nats.js.client import JetStreamContext


async def observed_ack(
    js: JetStreamContext, stream: str, consumer: str, sequence: int
) -> ConsumerInfo:
    async with asyncio.timeout(2):
        while True:
            info: ConsumerInfo = await js.consumer_info(stream, consumer)
            if (
                info.ack_floor is not None
                and info.ack_floor.stream_seq >= sequence
                and not info.num_ack_pending
            ):
                return info
            await asyncio.sleep(0.01)
