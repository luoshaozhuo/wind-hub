"""JetStream message lifecycle adapter for the Reliable Application port."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from nats.aio.client import Client

from sink_service.application.ports.reliable import ReliableMessagePort, SourceMetadata


class JetStreamMessage:
    """Expose durable source decisions without leaking NATS methods upstream."""

    def __init__(self, raw: Any) -> None:
        self.raw = raw
        self.data: bytes = raw.data
        self.subject: str = raw.subject
        source = raw.metadata
        self.metadata = SourceMetadata(
            num_pending=source.num_pending,
            num_delivered=source.num_delivered,
            timestamp=source.timestamp,
        )

    async def ack(self, timeout: float) -> None:
        await self.raw.ack_sync(timeout=timeout)

    async def retry(self, delay: float) -> None:
        await self.raw.nak(delay=delay)

    async def extend(self) -> None:
        await self.raw.in_progress()


class BoundedPull:
    """通过 JetStream NEXT 协议同时限制条数、Broker 字节数和等待时间。"""

    def __init__(
        self, client: Client, stream: str, durable: str, *, messages: int, size: int, wait_ms: int
    ) -> None:
        self._client = client
        self._subject = f"$JS.API.CONSUMER.MSG.NEXT.{stream}.{durable}"
        self._messages = messages
        self._size = size
        self._wait = wait_ms / 1000
        # nats-py 2.16 的 fetch 没有 max_bytes 参数。为到期响应预留少量往返时间。
        self._request = json.dumps(
            {
                "batch": messages,
                "max_bytes": size,
                "expires": (wait_ms - min(5, wait_ms // 10)) * 1_000_000,
            }
        ).encode()

    async def fetch(self) -> list[ReliableMessagePort]:
        """每次使用独立收件箱，迟到的响应不能进入下一批或绕过其预算。"""
        if not self._client.is_connected:
            raise ConnectionError("JetStream connection unavailable")
        inbox = self._client.new_inbox()
        subscription = await self._client.subscribe(
            inbox, pending_msgs_limit=self._messages + 1, pending_bytes_limit=self._size + 1024
        )
        result: list[ReliableMessagePort] = []
        try:
            async with asyncio.timeout(self._wait):
                await self._client.publish(self._subject, self._request, reply=inbox)
                while len(result) < self._messages:
                    raw = await subscription.next_msg(timeout=self._wait)
                    headers = raw.headers or {}
                    status = headers.get("Status")
                    if status and not raw.reply:
                        description = headers.get("Description", "")
                        if status == "408" or (
                            status == "409"
                            and result
                            and "maxbytes" in description.lower().replace(" ", "")
                        ):
                            break
                        raise RuntimeError(f"JetStream pull {status}: {description}")
                    result.append(JetStreamMessage(raw))
        except TimeoutError:
            # 已收到的部分批次仍有独立确认责任。
            pass
        finally:
            await subscription.unsubscribe()
        return result
