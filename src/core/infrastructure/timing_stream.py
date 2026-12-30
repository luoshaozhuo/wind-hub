"""独立诊断传输。仅在优雅关闭时移交未确认的追溯消息。"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import tempfile
import time
from collections import Counter, deque
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from uuid import uuid4

from nats.aio.client import Client
from nats.js.client import JetStreamContext

from contracts import storage_service_pb2 as pb

_LOG = logging.getLogger(__name__)
ROLES = ("COLLECTOR", "SINK", "EM", "COMMANDER", "GATEWAY", "GENERATOR")
TOPIC = "control_trace"


def component(value: str) -> str:
    """只接受单个安全的主题分段。"""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value):
        raise ValueError("invalid trace subject component")
    return value


def stream_name(farm: str) -> str:
    """隔离不同风场的消费位点。"""
    return "CONTROL_TRACE_" + component(farm)


def subject(row: pb.ControlRecord) -> str:
    """从记录身份生成精确主题，禁止通配及跨风场替换。"""
    role = row.stage.removesuffix("_timing")
    if role.upper() not in ROLES or row.stage != role.lower() + "_timing":
        raise ValueError("invalid timing stage")
    return f"wh.trace.{component(row.farm_id)}.{role}.{component(row.device_id)}"


def timing_key(role: str) -> bytes:
    """凭据只用于该角色的时序记录，不授予 RPC 权限。"""
    key = os.getenv(f"WIND_HUB_TIMING_{role}_KEY", "")
    if len(key) < 32 or not key.isascii() or not key.isprintable() or " " in key:
        raise ValueError("invalid trace key")
    if any(
        key == value
        for name, value in os.environ.items()
        if name.startswith("WIND_HUB_") and name.endswith("_TOKEN")
    ):
        raise ValueError("trace key shared with service credential")
    return key.encode()


def decode(payload: bytes, farm: str, keys: dict[str, bytes] | None = None) -> pb.ControlRecord:
    """中转校验范围，存储端另做强制验签。"""
    if not 32 < len(payload) <= 8192:
        raise ValueError("invalid timing size")
    row = pb.ControlRecord.FromString(payload[32:])
    subject(row)
    if row.farm_id != farm or row.unit != "json" or not row.HasField("source_ns"):
        raise ValueError("invalid timing scope")
    if keys is not None:
        key = keys.get(row.stage.removesuffix("_timing").upper())
        if not key or not hmac.compare_digest(
            payload[:32], hmac.digest(key, payload[32:], "sha256")
        ):
            raise ValueError("invalid timing signature")
    return row


async def quiet_error(error: Exception) -> None:
    """由连接任务汇总故障，不在每次重连打印地址或令牌。"""


@dataclass(frozen=True, slots=True)
class Mark:
    """入队后调用方不再修改本次事件字段。"""

    device: str
    signal: str
    at: int
    revision: str
    cycle: str
    request: str
    command: str
    detail: dict[str, Any]
    received: int
    wire: bytes | None = None
    detail_json: str | None = None


# 只保留标量，避免满队时每次老年代回收遍历数百万个寄存器明细。
type _Packed = tuple[str, str, int, str, str, str, str, int, str]


def _unpack(item: Mark | _Packed) -> Mark:
    if isinstance(item, Mark):
        return item
    device, signal, at, revision, cycle, request, command, received, value = item
    return Mark(
        device, signal, at, revision, cycle, request, command, {}, received, detail_json=value
    )


class TimingPublisher:
    """队列与网络只服务诊断，业务上报不等待发送，关闭时限时排空。"""

    def __init__(self, role: str, farm: str, mode: str) -> None:
        self.role = role
        self.farm = farm
        self.mode = mode
        self.instance = uuid4().hex
        self.sequence = 0
        self.confirmed = 0
        self.loss: Counter[str] = Counter()
        self._client: Client | None = None
        self._path: Path | None = None
        self._age_ns = 0
        self._held: Mark | None = None
        self._ready = asyncio.Event()
        self._read_failed = False
        self.restored = 0
        self.saved = 0
        self._queue: asyncio.Queue[Mark | _Packed] = asyncio.Queue(1024)
        self._staged: deque[Mark] = deque()
        self._packing: asyncio.Handle | None = None
        self._recent: deque[Mark] = deque(maxlen=256)
        self._closing = False
        self._until = 0.0
        self._task: asyncio.Task[None] | None = None
        self._key = b""
        self._pending: dict[tuple[str, str], tuple[Mark, asyncio.TimerHandle]] = {}

    def start(self) -> bool:
        """只有显式配置且有效的诊断发布端才启动后台任务。"""
        url = os.getenv("WIND_HUB_TRACE_NATS", "")
        if self.mode == "off" or not url or self._task:
            return False
        try:
            component(self.farm)
            self._key = timing_key(self.role)
            if self.role in {"COMMANDER", "GENERATOR", "GATEWAY", "COLLECTOR"}:
                service = component(os.getenv("SERVICE_ID", self.role.lower()))
                scope = {"GENERATOR": "data-generator"}.get(self.role, self.role.lower())
                root = Path(os.getenv("WIND_HUB_TRACE_DIRECTORY", f"/app/data/{scope}"))
                limit = int(os.getenv("WIND_HUB_TRACE_QUEUE_LIMIT", "100000"))
                seconds = int(os.getenv("WIND_HUB_TRACE_QUEUE_SECONDS", "900"))
                if limit < 1 or seconds < 1 or not root.is_absolute():
                    raise ValueError("invalid trace queue settings")
                self._path = root / f"{self.farm}.{self.role}.{service}.pending"
                self._age_ns = seconds * 1_000_000_000
                self._queue = asyncio.Queue(limit)
        except ValueError:
            _LOG.warning("Timing disabled: invalid scope or credential role=%s", self.role)
            return False
        self._closing = False
        self._ready.clear()
        self._task = asyncio.create_task(self._run(url), name="timing-publisher")
        return True

    def offer(self, item: Mark, verbose: bool, abnormal: bool) -> None:
        """只入队，不做网络 I/O、编码或持久化。"""
        if self._closing or (self._task is None and self._client is None):
            self.loss["offline"] += 1
            return
        if self.mode == "incident":
            if abnormal:
                self._until = time.monotonic() + 5
                while (
                    self._recent
                    and self._queue.qsize() + len(self._staged) < self._queue.maxsize - 1
                ):
                    self._enqueue(self._recent.popleft())
                self.loss["full"] += len(self._recent)
                self._recent.clear()
            elif verbose and time.monotonic() > self._until:
                self._recent.append(item)
                return
        if self.role in {"COLLECTOR", "SINK"} and item.cycle:
            key = (item.device, item.cycle)
            first = (self.role == "SINK" and item.signal == "receive") or (
                self.role == "COLLECTOR"
                and item.signal in {"read", "event"}
                and item.detail.get("mode") == "realtime"
            )
            if first and not abnormal and key not in self._pending and len(self._pending) < 256:
                handle = asyncio.get_running_loop().call_later(0.05, self._expire, key)
                self._pending[key] = item, handle
                return
            if item.signal == ("publish" if self.role == "COLLECTOR" else "redis_write"):
                pending = self._pending.pop(key, None)
                if pending:
                    start, timer = pending
                    timer.cancel()
                    if self.role == "COLLECTOR" and start.revision != item.revision:
                        self._enqueue(start)
                    else:
                        detail = {**start.detail, **item.detail}
                        if self.role == "SINK":
                            detail["device_config_id"] = start.revision
                        item = replace(item, detail=detail)
        self._enqueue(item)

    def _expire(self, key: tuple[str, str]) -> None:
        """写入未发生或超过归并窗口时，独立发出已观察阶段。"""
        start, _ = self._pending.pop(key)
        if self._closing or (self._task is None and self._client is None):
            self.loss["offline"] += 1
            return
        self._enqueue(start)

    def _pack_gateway(self) -> None:
        """在网络等待期间分片收拢网关寄存器明细，序号仍由发送端分配。"""
        self._packing = None
        for _ in range(min(16, len(self._staged))):
            mark = self._staged.popleft()
            if "address_version_updated_at" in mark.detail:
                try:
                    value = self._detail_json(mark.detail)
                except (ValueError, TypeError, OverflowError, RecursionError):
                    self.loss["encoding"] += 1
                    continue
                self._queue.put_nowait(
                    (
                        mark.device,
                        mark.signal,
                        mark.at,
                        mark.revision,
                        mark.cycle,
                        mark.request,
                        mark.command,
                        mark.received,
                        value,
                    )
                )
            else:
                self._queue.put_nowait(mark)
        if self._staged:
            self._packing = asyncio.get_running_loop().call_soon(self._pack_gateway)

    def _enqueue(self, item: Mark) -> None:
        if self._path and self._queue.qsize() + len(self._staged) >= self._queue.maxsize:
            if self._queue.empty():
                self._staged.popleft()
            else:
                self._queue.get_nowait()
                self._queue.task_done()
            self.loss["evicted"] += 1
        # 仅积压时启用。暂存与发送共用一个容量，后到事件不得越过待处理的明细。
        if self._staged or (
            self.role == "GATEWAY"
            and self._path
            and self._ready.is_set()
            and not self._closing
            and self._queue.qsize() >= 128
            and "address_version_updated_at" in item.detail
        ):
            self._staged.append(item)
            if self._packing is None:
                self._packing = asyncio.get_running_loop().call_soon(self._pack_gateway)
            return
        try:
            self._queue.put_nowait(item)
        except asyncio.QueueFull:
            self.loss["full"] += 1

    def _discard(self, reason: str) -> None:
        self._client = None
        self.loss[reason] += self._queue.qsize() + len(self._pending)
        for _, timer in self._pending.values():
            timer.cancel()
        self._pending.clear()
        while not self._queue.empty():
            self._queue.get_nowait()
            self._queue.task_done()
        self._recent.clear()
        self._until = 0

    @staticmethod
    def _detail_json(detail: dict[str, Any]) -> str:
        value = json.dumps(detail, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        if len(value.encode()) > 4000:
            raise ValueError("oversize diagnostic")
        return value

    def _encode(self, item: Mark) -> tuple[str, bytes]:
        if item.wire is not None:
            return f"wh.trace.{self.farm}.{self.role.lower()}.{component(item.device)}", item.wire
        revision, detail = item.revision, item.detail
        # 配置列只容纳完整摘要，带类型前缀的原始身份随诊断明细一起签名。
        if self.role in {"COLLECTOR", "SINK"} and re.fullmatch("(dev|pt)_[0-9a-f]{64}", revision):
            field = "device_config_id" if revision.startswith("dev_") else "point_table_id"
            detail = {**detail, field: revision}
            revision = revision.split("_", 1)[1]
        value = item.detail_json if item.detail_json is not None else self._detail_json(detail)
        n = self.sequence + 1
        row = pb.ControlRecord(
            farm_id=self.farm,
            device_id=item.device,
            instance_id=self.instance,
            stage=self.role.lower() + "_timing",
            source_ns=item.at,
            received_ns=item.received,
            seq=n,
            clock_source="UTC",
            sync_quality="UNKNOWN",
            resolution_ns=1000,
            config_hash=revision,
            cycle_id=item.cycle,
            request_id=item.request,
            command_id=item.command,
            signal_id=item.signal,
            unit="json",
            quality="GOOD",
            evidence_id=hashlib.sha256(f"{self.instance}:{n}:{item.signal}".encode()).hexdigest(),
        )
        row.value.value_text = value
        topic = subject(row)
        data = row.SerializeToString(deterministic=True)
        if len(data) > 8160:
            raise ValueError("oversize diagnostic")
        self.sequence = n
        return topic, hmac.digest(self._key, data, "sha256") + data

    def _restore(self, path: Path) -> deque[Mark]:
        """仅接收同角色、同风场、签名有效的原始追溯报文。"""
        items: deque[Mark] = deque(maxlen=self._queue.maxsize)
        if not path.exists():
            return items
        with path.open("rb") as stream:
            while header := stream.read(2):
                size = int.from_bytes(header, "big")
                if len(header) != 2 or not 32 < size <= 8192:
                    raise ValueError("invalid trace frame")
                data = stream.read(size)
                if len(data) != size:
                    raise ValueError("incomplete trace frame")
                row = decode(data, self.farm, {self.role: self._key})
                if len(items) == items.maxlen:
                    self.loss["evicted"] += 1
                items.append(
                    Mark(
                        row.device_id,
                        row.signal_id,
                        row.source_ns,
                        row.config_hash,
                        row.cycle_id,
                        row.request_id,
                        row.command_id,
                        {},
                        time.time_ns(),
                        data,
                    )
                )
        return items

    def _unconfirmed(self) -> Iterator[Mark | _Packed]:
        if self._held is not None:
            yield self._held
            self._held = None
            self._queue.task_done()
        while not self._queue.empty():
            yield self._queue.get_nowait()
            self._queue.task_done()

    def _save(self, path: Path, marks: list[Mark | _Packed]) -> None:
        """发送任务退出后独占队列，临时文件完整落盘后原子替换。"""
        if not marks:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            tmp = Path(stream.name)
            try:
                now = time.time_ns()
                for item in marks:
                    mark = _unpack(item)
                    if now - mark.received >= self._age_ns:
                        self.loss["expired"] += 1
                        continue
                    try:
                        _, data = self._encode(mark)
                    except (ValueError, TypeError, OverflowError, RecursionError):
                        self.loss["encoding"] += 1
                        continue
                    stream.write(len(data).to_bytes(2, "big") + data)
                    self.saved += 1
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                if self.saved:
                    tmp.replace(path)
                else:
                    path.unlink(missing_ok=True)
            finally:
                tmp.unlink(missing_ok=True)

    async def _send(self, js: JetStreamContext, item: Mark) -> None:
        if self._path and time.time_ns() - item.received >= self._age_ns:
            self.loss["expired"] += 1
            return
        try:
            topic, data = self._encode(item)
        except (ValueError, TypeError, OverflowError, RecursionError):
            self.loss["encoding"] += 1
            return
        try:
            async with asyncio.timeout(0.25):
                ack = await js.publish(
                    topic,
                    data,
                    timeout=0.2,
                    stream=stream_name(self.farm),
                    headers={"Nats-Msg-Id": hashlib.sha256(data).hexdigest()}
                    if self._path
                    else None,
                )
                if ack.stream != stream_name(self.farm):
                    raise ValueError("unexpected timing stream")
        except (Exception, asyncio.CancelledError):
            if self._path:
                self._held = replace(item, wire=data)
                self.loss["publish_errors"] += 1
            else:
                self.loss["unconfirmed"] += 1
            raise
        self.confirmed += 1

    async def _resume(self, path: Path) -> None:
        """恢复期间新帧继续入原队，交接后释放旧批次的全部引用。"""
        restored = await asyncio.to_thread(self._restore, path)
        self.restored = len(restored)
        incoming = self._queue
        limit = incoming.maxsize
        merged: asyncio.Queue[Mark | _Packed] = asyncio.Queue(limit)
        while restored:
            # 已经超容的前缀不必再进入发送队列。
            for _ in range(min(512, len(restored))):
                if merged.qsize() + len(restored) + incoming.qsize() > limit:
                    if not merged.empty():
                        merged.get_nowait()
                        merged.task_done()
                    else:
                        restored.popleft()
                        self.loss["evicted"] += 1
                        continue
                    self.loss["evicted"] += 1
                merged.put_nowait(restored.popleft())
            await asyncio.sleep(0)
        if merged.empty():
            return
        while not incoming.empty():
            for _ in range(min(512, incoming.qsize())):
                if merged.full():
                    merged.get_nowait()
                    merged.task_done()
                    self.loss["evicted"] += 1
                merged.put_nowait(incoming.get_nowait())
                incoming.task_done()
            if not incoming.empty():
                await asyncio.sleep(0)
        self._queue = merged

    async def _run(self, url: str) -> None:
        try:
            if self._path:
                await self._resume(self._path)
        except Exception:
            self._read_failed = True
            self.loss["restore_errors"] += 1
            _LOG.exception("Trace restore failed, preserving source role=%s", self.role)
        finally:
            self._ready.set()
        await self._publish_loop(url)

    async def _publish_loop(self, url: str) -> None:
        while True:
            client = Client()
            try:
                async with asyncio.timeout(2):
                    await client.connect(
                        url,
                        allow_reconnect=False,
                        connect_timeout=1,
                        error_cb=quiet_error,
                        ping_interval=2,
                        max_outstanding_pings=1,
                        pending_size=131072,
                    )
                js = client.jetstream()
                self._client = client
                while client.is_connected:
                    try:
                        if self._held is None:
                            async with asyncio.timeout(0.25):
                                self._held = _unpack(await self._queue.get())
                    except TimeoutError:
                        continue
                    if not client.is_connected:
                        break
                    item, self._held = self._held, None
                    try:
                        await self._send(js, item)
                    finally:
                        if self._held is None:
                            self._queue.task_done()
            except Exception:
                self.loss["connection_errors"] += 1
            finally:
                # 已编号的在途消息按未知回执记账。尚未发送的事件保留原顺序。
                self._client = None
                try:
                    async with asyncio.timeout(0.25):
                        await client.close()
                except Exception:
                    self.loss["close_errors"] += 1
            await asyncio.sleep(0.25)

    async def close(self) -> None:
        """停止接收，结算待配对事件，限时等待发送确认。"""
        if self._task is None:
            return
        self._closing = True
        # 关闭时取消待执行回调，原样交给现有排空及持久化流程。
        if self._packing is not None:
            self._packing.cancel()
            self._packing = None
        while self._staged:
            self._queue.put_nowait(self._staged.popleft())
        if self._path:
            try:
                await asyncio.wait_for(self._ready.wait(), timeout=0.35)
            except TimeoutError:
                self._read_failed = True
                self.loss["restore_errors"] += 1
                _LOG.warning("Timing restore timed out role=%s", self.role)
        for mark, timer in self._pending.values():
            timer.cancel()
            self._enqueue(mark)
        self._pending.clear()
        try:
            await asyncio.wait_for(self._queue.join(), timeout=0.35)
        except TimeoutError:
            self.loss["drain_errors"] += 1
        self._task.cancel()
        _, pending = await asyncio.wait({self._task}, timeout=0.35)
        if pending:
            self.loss["shutdown_errors"] += 1
            _LOG.error("Unsettled timing publisher role=%s", self.role)
            return
        self._task = None
        if self._path and not self._read_failed:
            try:
                await asyncio.to_thread(self._save, self._path, list(self._unconfirmed()))
            except Exception:
                self.loss["save_errors"] += 1
                self.saved = 0
                _LOG.exception("Trace handoff failed role=%s", self.role)
        if self._held:
            self.loss["shutdown"] += 1
            self._held = None
            self._queue.task_done()
        self._discard("shutdown")
        if self._path:
            _LOG.info(
                "Timing handoff role=%s restored=%d saved=%d", self.role, self.restored, self.saved
            )
        _LOG.info(
            "Timing final role=%s instance=%s attempted=%d confirmed=%d dropped=%d counters=%s",
            self.role,
            self.instance,
            self.sequence,
            self.confirmed,
            sum(v for k, v in self.loss.items() if not k.endswith("_errors")),
            dict(self.loss),
        )
