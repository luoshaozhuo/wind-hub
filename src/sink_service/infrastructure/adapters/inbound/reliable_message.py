"""JetStream message lifecycle adapter for the Reliable Application port."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any

from nats.aio.client import Client
from nats.errors import Error as NatsError

from sink_service.application.ports.reliable import ReliableMessagePort, SourceMetadata


class JetStreamMessage:
    """Expose durable source decisions without leaking NATS methods upstream."""

    def __init__(self, raw: Any) -> None:
        self.raw = raw
        self.data: bytes = raw.data
        self.subject: str = raw.subject
        source = raw.metadata
        if source.num_delivered > 1 and hasattr(source, "sequence"):
            logging.getLogger(__name__).warning(
                "JetStream redelivery consumer=%s stream_seq=%d consumer_seq=%d delivery_count=%d",
                source.consumer,
                source.sequence.stream,
                source.sequence.consumer,
                source.num_delivered,
            )
        self.metadata = SourceMetadata(
            num_pending=source.num_pending,
            num_delivered=source.num_delivered,
            timestamp=source.timestamp,
            stream_sequence=getattr(getattr(source, "sequence", None), "stream", 0),
        )

    async def ack(self, timeout: float) -> None:
        async with asyncio.timeout(timeout):
            await self.raw.ack()
        if os.getenv("WIND_HUB_LOG_ACK") == "1":
            meta = self.raw.metadata
            logging.getLogger(__name__).info(
                "Sink AckSent stream=%s seq=%s consumer=%s attempt=%d",
                getattr(meta, "stream", None),
                getattr(getattr(meta, "sequence", None), "stream", None),
                getattr(meta, "consumer", None),
                meta.num_delivered,
            )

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
        self._flush_task: asyncio.Task[None] | None = None
        # 服务端先结束拉取，剩余预算留给排队、网络及事件循环调度。
        self._request = json.dumps(
            {
                "batch": messages,
                "max_bytes": size,
                "expires": wait_ms * 500_000,
            }
        ).encode()

    async def _flush_inbox(self) -> None:
        """让客户端自行结算 PING，避免取消仍在其 PONG 队列里的 Future。"""
        try:
            await self._client.flush(timeout=1)
        except (TimeoutError, ConnectionError, NatsError) as exc:
            logging.getLogger(__name__).warning("Pull flush incomplete: %s", exc)
        except Exception:
            logging.getLogger(__name__).exception("Unexpected JetStream pull flush failure")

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
            loop = asyncio.get_running_loop()
            deadline = loop.time() + self._wait
            async with asyncio.timeout_at(deadline):
                await self._client.publish(self._subject, self._request, reply=inbox)
            # next_msg 自身拥有超时；避免外层取消恰好丢弃已经出队的响应。
            while len(result) < self._messages:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    raise TimeoutError
                raw = await subscription.next_msg(timeout=remaining)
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
            # 超时与本地投递可能同轮发生。先接管已在本收件箱排队的消息，
            # 不跨请求复用额度，也不对无法确认是否交付的消息发 ACK。
            logging.getLogger(__name__).warning(
                "JetStream local pull deadline consumer=%s accepted=%d pending=%s",
                self._subject,
                len(result),
                subscription.pending_msgs,
            )
            # 先跨过同连接的 PING/PONG 屏障，再检查已到达的首投。仅超时路径
            # 使用独立短清理预算，屏障失败也不丢弃已经收取的消息。
            # 同一 Durable 最多保留一个屏障。旧 PING 不能证明新收件箱已排空。
            # PONG 只证明服务端收到请求，未证明拉取结束。在原清理预算内继续收至终止帧。
            cleanup_deadline = loop.time() + min(0.1, self._wait)
            if self._flush_task is None or self._flush_task.done():
                self._flush_task = asyncio.create_task(self._flush_inbox())
                await asyncio.wait({self._flush_task}, timeout=min(0.1, self._wait))
            before = len(result)
            while len(result) < self._messages:
                remaining = cleanup_deadline - loop.time()
                if remaining <= 0 and not subscription.pending_msgs:
                    break
                try:
                    raw = await subscription.next_msg(timeout=max(0.001, remaining))
                except TimeoutError:
                    break
                if not raw.reply:
                    break
                result.append(JetStreamMessage(raw))
            logging.getLogger(__name__).info(
                "JetStream pull close consumer=%s inbox=%s recovered=%d pending=%s",
                self._subject,
                inbox,
                len(result) - before,
                subscription.pending_msgs,
            )
        finally:
            await subscription.unsubscribe()
        return result
