"""秒级可靠批次与有界 PubAck 关联。"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import msgspec
from nats.aio.client import Client
from nats.aio.msg import Msg

from collector.application.batch_builder import PackedFrame

if TYPE_CHECKING:
    from .publisher import CollectorPublisher


@dataclass(frozen=True, slots=True)
class Limits:
    """由 Configuration 编译的转发预算。"""

    reliable_period_s: int = 1
    reliable_buffer_minutes: int = 15
    max_inflight_messages: int = 512
    max_inflight_bytes: int = 16777216
    puback_timeout_s: int = 2
    send_slice_frames: int = 32
    ack_slice_count: int = 64
    slice_us: int = 1000
    redis_inflight_requests: int = 256
    redis_inflight_bytes: int = 8388608

    redis_connection_ratio: float = 0.5

    def __post_init__(self) -> None:
        for field in fields(self):
            n = getattr(self, field.name)
            if field.name == "redis_connection_ratio":
                if type(n) not in (int, float) or not 0 <= n <= 1:
                    raise ValueError(field.name)
                continue
            if type(n) is not int or not 0 < n <= 2**31 - 1:
                raise ValueError(field.name)
        if self.reliable_period_s > self.reliable_buffer_minutes * 60:
            raise ValueError("可靠发送周期超过缓存时长")

    @classmethod
    def parse(cls, settings: dict[str, Any]) -> Limits:
        return cls(**{f.name: settings[f.name] for f in fields(cls)})


@dataclass(slots=True)
class Pending:
    frame: PackedFrame
    first: float
    sent: float = 0
    due: float = 0
    attempts: int = 0
    reply: str = ""


class ReliableSender:
    """仅在确认后交还 FIFO 责任。重连和重试更换回复地址，保留业务身份。"""

    def __init__(self, owner: CollectorPublisher, limits: Limits, stream: str) -> None:
        self.owner = owner
        self.limits = limits
        self.stream = stream
        self.pending: dict[str, Pending] = {}
        self.busy: set[str] = set()
        self.replies: dict[str, Pending] = {}
        self.client: Client | None = None
        self.prefix = ""
        self.seq = 0
        self.used = 0
        self.wake = asyncio.Event()
        self.acks = 0
        self.started = 0.0
        self.retries = 0
        self.invalid = 0

    async def receive(self, msg: Msg) -> None:
        """通信库同一订阅串行回调。无效或迟到确认不改变配额。"""
        item = self.replies.get(msg.subject)
        try:
            if not item or not msg.subject.startswith(self.prefix) or len(msg.data) > 4096:
                raise ValueError
            data = msgspec.json.decode(msg.data)
            if (
                not isinstance(data, dict)
                or "error" in data
                or data.get("stream") != self.stream
                or type(data.get("seq")) is not int
                or data["seq"] <= 0
            ):
                raise ValueError
        except (ValueError, msgspec.DecodeError):
            self.invalid += 1
        else:
            del self.replies[msg.subject]
            del self.pending[item.frame.batch_id]
            self.busy.remove(item.frame.route)
            self.used -= len(item.frame.payload)
            self.owner._confirmed(item.frame, time.monotonic() - item.sent)
            self.wake.set()
        self.acks += 1
        if (
            self.acks >= self.limits.ack_slice_count
            or time.monotonic() - self.started >= self.limits.slice_us / 1e6
        ):
            self.acks = 0
            await asyncio.sleep(0)
            self.started = time.monotonic()

    async def _submit(self, item: Pending) -> None:
        owner = self.owner
        frame = item.frame
        if item.attempts:
            self.retries += 1
            self.replies.pop(item.reply, None)
        item.attempts += 1
        try:
            async with asyncio.timeout(owner._enqueue_timeout_s):
                client = await owner._connect()
                if client is not self.client:
                    self.prefix = "_INBOX." + uuid4().hex + "."
                    await client.subscribe(
                        self.prefix + "*",
                        cb=self.receive,
                        pending_msgs_limit=self.limits.max_inflight_messages * 2,
                        pending_bytes_limit=self.limits.max_inflight_messages * 4096,
                    )
                    self.client = client
                    # 新订阅不再接收旧代确认。保留主题占用和原帧，立即重试旧代未决项。
                    for pending in self.pending.values():
                        if pending is not item:
                            pending.due = 0
                self.seq += 1
                item.reply = self.prefix + str(self.seq)
                self.replies[item.reply] = item
                item.sent = time.monotonic()
                item.due = item.sent + self.limits.puback_timeout_s
                owner._attempt(frame)
                await client.publish(
                    frame.route,
                    frame.payload,
                    reply=item.reply,
                    headers={"Nats-Msg-Id": frame.batch_id, "Nats-Expected-Stream": self.stream},
                )
        except Exception as exc:
            owner.last_error = type(exc).__name__
            self.replies.pop(item.reply, None)
            owner.unconfirmed += 1
            item.due = time.monotonic() + min(5.0, 0.05 * 2 ** min(item.attempts, 7))

    def _observe(self, now: float) -> None:
        t = self.owner._telemetry
        if t is None:
            return
        queue = self.owner._queue
        age = now - next(iter(self.pending.values())).first if self.pending else 0.0
        for key, v in (
            ("pending", queue.reliable_depth),
            ("inflight", len(self.pending)),
            ("inflight_bytes", self.used),
            ("oldest_s", age),
            ("retries", self.retries),
            ("invalid_ack", self.invalid),
        ):
            t.gauge("collector.reliable." + key, v)

    async def run(self) -> None:
        """绝对周期确定本轮边界，确认恢复容量后立即继续本轮。"""
        q = self.owner._queue
        lim = self.limits
        period = lim.reliable_period_s
        tick = time.monotonic() + period
        end = 0
        spacing = 0.0
        next_send = 0.0
        while True:
            self.wake.clear()
            start = time.monotonic()
            if start >= tick or self.owner._closing:
                # 大批次在本轮前半段分片让出读取时间。跨轮积压、停机直接排空。
                depth = q.reliable_depth
                spacing = (
                    min(period, 1.0) / (2 * depth)
                    if depth > lim.max_inflight_messages and q.peek(end) is None
                    else 0.0
                )
                next_send = start
                end = q.sequence
                if start >= tick:
                    tick += (int((start - tick) // period) + 1) * period
            count = 0
            for item in tuple(self.pending.values()):
                if item.due > start or self.pending.get(item.frame.batch_id) is not item:
                    continue
                if item.reply in self.replies:
                    self.owner.unconfirmed += 1
                await self._submit(item)
                count += 1
                if count >= lim.send_slice_frames or time.monotonic() - start >= lim.slice_us / 1e6:
                    break
            retries = count
            while (
                len(self.pending) < lim.max_inflight_messages
                and count < lim.send_slice_frames
                and (not count or time.monotonic() - start < lim.slice_us / 1e6)
            ):
                frame = q.peek(end)
                if (
                    frame is None
                    or self.used + len(frame.payload) > lim.max_inflight_bytes
                    or frame.batch_id in self.pending
                    or frame.route in self.busy
                ):
                    break
                item = Pending(await q.get(True), time.monotonic())
                self.pending[frame.batch_id] = item
                self.busy.add(frame.route)
                self.used += len(frame.payload)
                await self._submit(item)
                count += 1
            self._observe(time.monotonic())
            if count:
                next_send += (count - retries) * spacing
                delay = 0.0
                if spacing and not retries and not self.owner._closing and q.peek(end) is not None:
                    # 只给新发送让时，限制单次让时，落后时立即追赶。
                    delay = max(0.0, min(0.005, next_send - time.monotonic()))
                await asyncio.sleep(delay)
                continue
            due = min((v.due for v in self.pending.values()), default=tick)
            try:
                async with asyncio.timeout_at(min(due, tick)):
                    await self.wake.wait()
            except TimeoutError:
                pass
