"""Realtime Redis, Kafka and Modbus TCP Server outputs.

These adapters do not parse NATS messages, select source points, or run schedulers.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import struct
import time
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from functools import lru_cache
from importlib import import_module
from typing import Any, Protocol, cast
from uuid import uuid4

from pydantic import TypeAdapter
from pymodbus.datastore import ModbusServerContext

from core.infrastructure.control_archive import timing_sink
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.output_quota import SubmissionWindow
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.secrets import resolve_secret

_REDIS_PAYLOAD = TypeAdapter(dict[str, Any])


# 只复用常用字节长度的 RESP 头，不缓存负载、密钥或会话。
_BULK_HEADERS = tuple(f"${size}\r\n".encode("ascii") for size in range(1025))


def _redis_command(*parts: str | bytes) -> bytes:
    chunks = [f"*{len(parts)}\r\n".encode("ascii")]
    append = chunks.append
    for part in parts:
        raw = part if isinstance(part, bytes) else part.encode("utf-8")
        size = len(raw)
        append(_BULK_HEADERS[size] if size < len(_BULK_HEADERS) else f"${size}\r\n".encode("ascii"))
        append(raw)
        append(b"\r\n")
    return b"".join(chunks)


@lru_cache(maxsize=4096)
def _quality_key(namespace: str, key: str) -> str:
    """为排序凭据保留独立键空间，避免与包含分隔符的点名冲突。"""
    return f"{namespace}:__wh_quality__:{hashlib.sha256(key.encode()).hexdigest()}"


# 前半区为测量键，后半区为同序质量水位，最后一个键是写入会话。
_REDIS_BATCH_CAS = """
if redis.replicate_commands then redis.replicate_commands() end
if redis.call('GET',KEYS[#KEYS])~=ARGV[#ARGV] then
    return redis.error_reply('STALE_SESSION')
end
redis.call('SET',KEYS[#KEYS],ARGV[#ARGV],'PX',86400000)
local result={}
local clock=redis.call('TIME')
local now=clock[1]*1000+math.floor(clock[2]/1000)
local count=(#KEYS-1)/2
for i=1,count do
    local base=(i-1)*4
    local key,watermark=KEYS[i],KEYS[count+i]
    local payload,stamp,id,expiry=ARGV[base+1],ARGV[base+2],ARGV[base+3],ARGV[base+4]
    local cur=redis.call('GET',key)
    local previous=cur or redis.call('GET',watermark)
    local old=previous and cjson.decode(previous)
    local code=1
    if old then
        local at=old.quality_time or old.sample_time
        if at>stamp then
            code=0
        elseif at==stamp then
            if (old.quality_sample_id or old.sample_id)==id
                and old.data_level==cjson.decode(payload).data_level then
                code=2
            else
                code=-1
            end
        end
    end
    if code==1 and expiry~='' and tonumber(expiry)<=now then code=0 end
    if code==1 then
        local retained=false
        if cur and expiry~='' and not string.find(payload, '"quality":"good"',1,true) then
            local incoming=cjson.decode(payload)
            if old.value~=cjson.null and old.point_table_id==incoming.point_table_id
                and old.data_level==incoming.data_level
                and old.business_point_id==incoming.business_point_id
                and old.unit==incoming.unit then
                -- 保留原始数字文本，防止 Lua 双精度转换损坏大整数。
                local pos=string.find(cur, ',"quality_time":',1,true) or #cur
                local body,n=string.gsub(string.sub(cur,1,pos-1),
                    '"quality":"[a-z_]+"','"quality":'..cjson.encode(incoming.quality),1)
                if n==1 then
                    payload=body..',"quality_time":'..cjson.encode(stamp)
                        ..',"quality_sample_id":'..cjson.encode(id)..'}'
                    retained=true
                    local fence=cjson.encode({sample_time=stamp,sample_id=id,
                        data_level=incoming.data_level})
                    redis.call('SET',watermark,fence,'PXAT',expiry)
                end
            end
        end
        local ttl=retained and redis.call('PTTL',key)
        if ttl and ttl>=0 and now+ttl<=tonumber(expiry) then
            redis.call('SET',key,payload,'KEEPTTL')
        elseif expiry=='' then
            redis.call('SET',key,payload)
        else
            redis.call('SET',key,payload,'PXAT',expiry)
        end
        if not retained and old and (not cur or old.quality_time) then
            redis.call('DEL',watermark)
        end
    end
    result[i]=code
end
return result
"""


@dataclass(frozen=True, slots=True)
class RedisBatchOutcome(BatchOutcome):
    """为共享写入器保留每个 CAS 冲突的准确位置。"""

    conflicts: tuple[int, ...] = ()


def _bulk(raw: bytes) -> bytes:
    size = len(raw)
    header = _BULK_HEADERS[size] if size < len(_BULK_HEADERS) else f"${size}\r\n".encode()
    return header + raw + b"\r\n"


@lru_cache(maxsize=4096)
def _encoded_keys(
    namespace: str, farm: str, collector: str, device: str, point: str
) -> tuple[bytes, bytes]:
    key = ":".join((namespace, farm, collector, device, point))
    return _bulk(key.encode()), _bulk(_quality_key(namespace, key).encode())


_REDIS_EVAL = _bulk(b"EVAL") + _bulk(_REDIS_BATCH_CAS.encode())


class RedisOutput:
    """One serial RESP2 connection with atomic per-point monotonic writes."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        namespace: str,
        timeout_ms: int,
        credential_ref: str = "",
        db_index: int = 0,
        valid_from_ms: int = 0,
        valid_to_ms: int = 2**63,
    ) -> None:
        if type(db_index) is not int or db_index < 0:
            raise ValueError("Redis db_index must be a nonnegative integer")
        if not namespace or any(char.isspace() for char in namespace):
            raise ValueError("invalid Redis namespace")
        self._host, self._port = host, port
        self._namespace = namespace
        self._session_key = f"{namespace}:__wh_session__:{uuid4().hex}"
        self._token = ""
        self._credential_ref = credential_ref
        self._db_index = db_index
        self._valid_from = valid_from_ms
        self._valid_to = valid_to_ms
        self._timeout = timeout_ms / 1000
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock = asyncio.Lock()

    def _authorized(self) -> bool:
        return self._valid_from <= time.time_ns() // 1_000_000 < self._valid_to

    async def _connect(self) -> None:
        if not self._authorized():
            raise ValueError("Redis grant expired")
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(self._host, self._port),
            timeout=self._timeout,
        )
        try:
            credential = resolve_secret(self._credential_ref)
            if credential is not None:
                if credential.lstrip().startswith("{"):
                    try:
                        identity = json.loads(credential)
                    except json.JSONDecodeError as exc:
                        raise ValueError("invalid Redis ACL Secret JSON") from exc
                else:
                    identity = credential
                arguments: tuple[str, ...]
                if isinstance(identity, str):
                    arguments = ("AUTH", identity)
                elif (
                    isinstance(identity, dict)
                    and isinstance(identity.get("username"), str)
                    and isinstance(identity.get("password"), str)
                ):
                    arguments = ("AUTH", identity["username"], identity["password"])
                else:
                    raise ValueError("Redis Secret must be password or ACL JSON")
                writer.write(_redis_command(*arguments))
                await asyncio.wait_for(writer.drain(), timeout=self._timeout)
                answer = await asyncio.wait_for(reader.readline(), timeout=self._timeout)
                if answer != b"+OK\r\n":
                    raise ConnectionError("Redis authentication failed")
            # SELECT is per connection. Reconnect must select again; otherwise
            # Redis silently writes to DB 0 after a transport interruption.
            if self._db_index:
                writer.write(_redis_command("SELECT", str(self._db_index)))
                await asyncio.wait_for(writer.drain(), timeout=self._timeout)
                selected = await asyncio.wait_for(reader.readline(), timeout=self._timeout)
                if selected != b"+OK\r\n":
                    raise ConnectionError("Redis SELECT failed")
            # 认证和选库之后才允许切换会话。旧连接的迟到脚本必须在服务端失效。
            token = uuid4().hex
            writer.write(_redis_command("SET", self._session_key, token, "PX", "86400000"))
            await asyncio.wait_for(writer.drain(), timeout=self._timeout)
            if await asyncio.wait_for(reader.readline(), timeout=self._timeout) != b"+OK\r\n":
                raise ConnectionError("Redis session fence not acknowledged")
            self._reader, self._writer, self._token = reader, writer, token
        except BaseException:
            writer.close()
            raise

    async def fence_unknown(self) -> None:
        """保持写入所有权，直到新会话得到同库确认，不重发结果未知的旧批次。"""
        delay = 0.1
        async with self._lock:
            while self._writer is None:
                try:
                    await self._connect()
                except OSError:
                    await asyncio.sleep(delay)
                    delay = min(2.0, delay * 2)

    async def open(self) -> None:
        async with self._lock:
            if self._writer is None:
                await self._connect()

    async def close(self) -> None:
        async with self._lock:
            writer, self._writer = self._writer, None
            self._reader = None
            if writer is not None:
                writer.close()
                await writer.wait_closed()

    async def _integer_array(self, count: int) -> list[int]:
        """一次 EVAL 共用应答期限，保留逐项结算和异常断连语义。"""
        reader = self._reader
        if reader is None:
            raise ConnectionError("Redis output is disconnected")
        async with asyncio.timeout(self._timeout):
            header = await reader.readline()
            if header.startswith(b"-"):
                raise ConnectionError("Redis batch script failed")
            if header != f"*{count}\r\n".encode("ascii"):
                raise ConnectionError("unexpected Redis batch response")
            # CAS 的最短应答为四字节。按最短长度整块读，不能读入下一条应答。
            try:
                block = await reader.readexactly(4 * count)
            except asyncio.IncompleteReadError as exc:
                raise ConnectionError("truncated Redis batch response") from exc
            if block == b":1\r\n" * count:
                return [1] * count
            # 冲突项 :-1 比其余项多一字节，补齐剩余行后逐项验证。
            parts = [block]
            for _ in range(count - block.count(b"\r\n")):
                parts.append(await reader.readline())
            lines = b"".join(parts).split(b"\r\n")
            if len(lines) != count + 1 or lines[-1]:
                raise ConnectionError("truncated Redis batch response")
            codes = {b":0": 0, b":1": 1, b":2": 2, b":-1": -1}
            try:
                return [codes[line] for line in lines[:-1]]
            except KeyError as exc:
                raise ConnectionError("invalid Redis batch item") from exc

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        if not samples:
            return BatchOutcome((), ())
        if len(samples) > 500:
            # 确定性业务拒绝：本批次从未发送，可安全重试；不得误判为
            # 原生 UNKNOWN 而永久隔离物理端点。
            return BatchOutcome(
                (), (), error="Redis output batch exceeds 500 points", failed_attempts=1
            )
        return await self.write_window(samples)

    def _encode_batch(self, samples: tuple[DeliveryPoint, ...]) -> bytes:
        keys: list[bytes] = []
        watermarks: list[bytes] = []
        arguments: list[bytes] = []
        previous: DeliveryPoint | None = None
        for sample in samples:
            key, watermark = _encoded_keys(
                self._namespace,
                sample.wind_farm_id,
                sample.collector_id,
                sample.device_id,
                sample.point_id,
            )
            keys.append(key)
            watermarks.append(watermark)
            # 同一采集帧的点共用时标。仅复用同一对象的编码，逐点保留有效期。
            if previous is None or sample.sample_time is not previous.sample_time:
                timestamp = sample.sample_time.astimezone(UTC).isoformat(timespec="microseconds")
                stamp = _bulk(timestamp.encode())
                sample_ms = int(sample.sample_time.timestamp() * 1000)
            if (
                previous is None
                or sample.sample_time is not previous.sample_time
                or sample.max_staleness_ms != previous.max_staleness_ms
            ):
                expiry = _bulk(
                    str(sample_ms + sample.max_staleness_ms).encode()
                    if sample.max_staleness_ms is not None
                    else b""
                )
            if previous is None or sample.publish_time is not previous.publish_time:
                published = sample.publish_time.isoformat().replace("+00:00", "Z")
            previous = sample
            payload = {
                "wind_farm_id": sample.wind_farm_id,
                "collector_id": sample.collector_id,
                "device_id": sample.device_id,
                "point_id": sample.point_id,
                "sample_id": sample.sample_id,
                "batch_id": sample.batch_id,
                "source_time": sample.source_time.isoformat() if sample.source_time else None,
                "point_table_id": sample.point_table_id,
                "data_level": sample.data_level,
                "business_point_id": sample.business_point_id,
                "unit": sample.unit,
                "value": sample.value,
                "quality": "bad"
                if sample.value is None and sample.quality == "good"
                else sample.quality,
                "sample_time": timestamp,
                "publish_time": published,
            }
            if isinstance(sample.value, float) and not math.isfinite(sample.value):
                raise ValueError("nonfinite Redis value")
            encoded = _REDIS_PAYLOAD.dump_json(payload)
            arguments.extend((_bulk(encoded), stamp, _bulk(sample.sample_id.encode()), expiry))
        # EVAL、脚本、键数、会话键和令牌，另加逐点两键四参数。
        return b"".join(
            (
                f"*{6 * len(keys) + 5}\r\n".encode(),
                _REDIS_EVAL,
                _bulk(str(2 * len(keys) + 1).encode()),
                *keys,
                *watermarks,
                _bulk(self._session_key.encode()),
                *arguments,
                _bulk(self._token.encode()),
            )
        )

    async def write_window(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        """同一写入权内只流水发送已就绪的两批，读完全部回执才释放连接。"""
        if not 1 <= len(samples) <= 1000:
            raise ValueError("invalid Redis window")
        async with self._lock:
            if self._writer is None:
                try:
                    await self._connect()
                except Exception as exc:
                    # 连接建立失败是确定性未发送（无任何命令字节离开本机）。
                    half_open, self._writer, self._reader = self._writer, None, None
                    if half_open is not None:
                        half_open.close()
                    return BatchOutcome(
                        (),
                        (),
                        error=str(exc) or type(exc).__name__,
                        failed_attempts=1,
                    )
            writer = self._writer
            if writer is None:
                return BatchOutcome((), (), error="Redis output is disconnected", failed_attempts=1)
            try:
                batches = (samples[:500], samples[500:]) if len(samples) > 500 else (samples,)
                command = b"".join(self._encode_batch(part) for part in batches)
            except Exception as exc:
                # 本地编码/校验失败发生在任何字节发送之前：确定性未写入。
                return BatchOutcome((), (), error=str(exc) or type(exc).__name__, failed_attempts=1)
            try:
                started = time.perf_counter()
                if not self._authorized():
                    return BatchOutcome((), (), error="Redis grant expired", failed_attempts=1)
                write_ns = time.time_ns()
                writer.write(command)
                async with asyncio.timeout(self._timeout):
                    await writer.drain()
                results: list[int] = []
                async with asyncio.timeout(self._timeout):
                    for part in batches:
                        results.extend(await self._integer_array(len(part)))
                latency_ms = (time.perf_counter() - started) * 1000
                if sink := timing_sink("SINK"):
                    ack_ns = time.time_ns()
                    for dev, bid, rev in {
                        (x.device_id, x.batch_id, x.point_table_id)
                        for x in samples
                        if x.wind_farm_id == sink.farm
                    }:
                        sink.timing(
                            device=dev,
                            signal="redis_write",
                            at=write_ns,
                            cycle=bid,
                            revision=rev,
                            verbose=True,
                            detail={
                                "T08": str(write_ns),
                                "T09": str(ack_ns),
                                "duration_ns": round(latency_ms * 1e6),
                                "results": {str(i): results.count(i) for i in (-1, 0, 1, 2)},
                            },
                        )
                # A deterministic same-timestamp identity conflict is
                # settled (not retryable) but never a successful delivery.
                # Reliable uses the error to transfer it to DLQ.
                if any(status not in (-1, 0, 1, 2) for status in results):
                    # An unexpected script result is not proof of a permanent
                    # business conflict; never send such a message to DLQ.
                    raise ConnectionError("unexpected Redis CAS result code")
                settled = tuple(
                    index for index, status in enumerate(results) if status in (-1, 0, 1, 2)
                )
                delivered = tuple(index for index, status in enumerate(results) if status in (1, 2))
                conflicts = [index for index, status in enumerate(results) if status == -1]
                error = f"Redis CAS conflicts at samples {conflicts}" if conflicts else ""
                return RedisBatchOutcome(
                    conflicts=tuple(conflicts),
                    delivered=delivered,
                    settled=settled,
                    error=error,
                    # Lua EVAL was acknowledged even when individual CAS
                    # comparisons rejected a business version.
                    successful_attempts=1,
                    failed_attempts=0,
                    successful_latencies_ms=(latency_ms,),
                    permanent=tuple(
                        index for index, status in enumerate(results) if status in (-1, 0)
                    ),
                )
            except (Exception, asyncio.CancelledError) as exc:
                # The script may have executed before its reply was lost.
                # Stable sample IDs and versions protect a subsequent retry.
                self._writer = None
                self._reader = None
                writer.transport.abort()
                # 取消后仍可能收到旧应答，下次写入必须重新建立会话。
                if isinstance(exc, asyncio.CancelledError):
                    raise
                return BatchOutcome(
                    (),
                    (),
                    error=str(exc) or type(exc).__name__,
                    failed_attempts=1,
                    native_unknown=True,
                )


@dataclass(slots=True)
class _KafkaWrite:
    """One source write awaiting partition-local physical batch settlement."""

    key: bytes
    payloads: tuple[bytes, ...]
    result: asyncio.Future[BatchOutcome]
    enqueued_at: float
    delivered: list[int] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    latency_weights: list[tuple[float, int]] = field(default_factory=list)
    successful_attempts: int = 0
    failed_attempts: int = 0
    submit_seconds: float = 0.0
    native_unknown: bool = False


# Each physical Builder owns contiguous slices of one or more original writes.
_KafkaSlice = tuple[_KafkaWrite, int, int]
_KafkaConfirmation = tuple[list[_KafkaSlice], Any, float]


class _NotEnqueuedError(RuntimeError):
    """客户端已经证明未交给发送队列。"""


class KafkaOutput:
    """Broker-confirmed Kafka binary device rows with partition-local batching."""

    def __init__(
        self,
        *,
        servers: list[str],
        topic: str,
        timeout_ms: int,
        credential_ref: str = "",
        linger_ms: int = 0,
        max_batch_size: int = 131072,
    ) -> None:
        if not servers or not topic:
            raise ValueError("Kafka brokers and topic must be configured")
        if type(linger_ms) is not int or not 0 <= linger_ms <= 10:
            raise ValueError("Kafka linger_ms must be 0..10")
        if type(max_batch_size) is not int or max_batch_size <= 0:
            raise ValueError("Kafka max_batch_size must be positive")
        self._servers, self._topic = servers, topic
        self._trace_ack = os.getenv("WIND_HUB_TRACE_LOG_ACK") == "1"
        self._timeout_ms = timeout_ms
        self._credential_ref = credential_ref
        self._max_batch_size = max_batch_size
        self._linger_ms = linger_ms
        self._producer: Any = None
        self._device_locks = tuple(asyncio.Lock() for _ in range(128))
        self._admission = SubmissionWindow()
        self._verified_epoch: tuple[str, str] | None = None
        self._partition_cache: OrderedDict[bytes, int] = OrderedDict()
        self._partition_queues: dict[int, list[_KafkaWrite]] = {}
        self._partition_workers: dict[int, asyncio.Task[None]] = {}
        self._settlements: set[asyncio.Task[None]] = set()
        self._closing = False

    @property
    def pending_confirmation_groups(self) -> int:
        return sum(not task.done() for task in self._settlements)

    def freeze_submissions(self, deadline: float) -> None:
        """进程退出时冻结新提交。已交给生产者的批次仍由原确认任务负责。"""
        self._admission.freeze(deadline)

    async def close_for_exit(self) -> None:
        """仅限即将退出的独占子进程。停止连接，不声明未决写入成功。"""
        if not self._admission.frozen:
            raise RuntimeError("Kafka submissions are not frozen")
        producer = self._producer
        if producer is None:
            return
        self._closing = True
        # 幂等 Producer.stop 会等待所有确认。排空期已过，只给连接清理留短窗。
        timer = asyncio.timeout(0.25)
        try:
            async with timer:
                await producer.stop()
        except TimeoutError:
            if not timer.expired():
                raise
            await producer.client.close()

    def _invalidate_partition_cache(self, _cluster: Any) -> None:
        """Never reuse a partition selected from obsolete broker metadata."""
        self._partition_cache.clear()

    async def topic_identity(self) -> tuple[str, str]:
        """从当前生产者连接独立查询，拒绝已关闭连接。"""
        from sink_service.infrastructure.adapters.outbound.kafka_identity import topic_identity

        if self._producer is None or self._closing:
            raise RuntimeError("Kafka producer not active")
        target = await topic_identity(self._producer.client, self._topic)
        if self._verified_epoch is None:
            self._verified_epoch = target
        return target

    async def open(self) -> None:
        if self._producer is not None:
            return
        producer_class = import_module("aiokafka").AIOKafkaProducer
        options: dict[str, Any] = {
            "bootstrap_servers": self._servers,
            "acks": "all",
            "enable_idempotence": True,
            # aiokafka 同时用此值作为失去 Leader 时的累加器 TTL。
            # 业务观察超时独立计时，不能把短观察窗当作原生批次寿命。
            "request_timeout_ms": max(40_000, self._timeout_ms),
            "linger_ms": 0,
            "max_batch_size": self._max_batch_size,
        }
        credential = resolve_secret(self._credential_ref)
        if credential is not None:
            try:
                secret = json.loads(credential)
            except json.JSONDecodeError as exc:
                raise ValueError("Kafka Secret must contain a JSON object") from exc
            if (
                not isinstance(secret, dict)
                or not isinstance(secret.get("username"), str)
                or not isinstance(secret.get("password"), str)
                or not secret["username"]
                or not secret["password"]
            ):
                raise ValueError("Kafka Secret requires username and password")
            options.update(
                security_protocol="SASL_SSL",
                sasl_mechanism="PLAIN",
                sasl_plain_username=secret["username"],
                sasl_plain_password=secret["password"],
            )
        producer = producer_class(**options)
        try:
            await producer.start()
        except BaseException:
            await producer.stop()
            raise
        self._partition_cache.clear()
        producer.client.cluster.add_listener(self._invalidate_partition_cache)
        self._producer = producer
        self._verified_epoch = None
        self._closing = False

    async def close(self) -> None:
        producer = self._producer
        if producer is not None:
            # Stop admission before draining submissions and their confirmations.
            # Normal STOP/Reload must never cancel an owned Broker Future.
            self._closing = True
            workers = tuple(self._partition_workers.values())
            if workers:
                await asyncio.gather(*(asyncio.shield(task) for task in workers))
            settlements = tuple(self._settlements)
            if settlements:
                await asyncio.gather(*(asyncio.shield(task) for task in settlements))
            producer.client.cluster.remove_listener(self._invalidate_partition_cache)
            self._partition_cache.clear()
            await producer.stop()
            self._producer = None

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        """Reject point-oriented writes; Kafka requires encoded device rows."""
        if not samples:
            return BatchOutcome((), ())
        return BatchOutcome((), (), "Kafka requires encoded complete device-wide records")

    async def write_encoded_batch(
        self, payloads: tuple[bytes, ...], *, key: bytes, stripe: int
    ) -> BatchOutcome:
        """Queue one Reliable write while retaining its device order and result.

        Args:
            payloads: Pre-encoded Kafka records, in source order.
            key: Immutable device routing key.
            stripe: Device lock index.

        Returns:
            Confirmation and failure indexes local to this write.
        """
        lock_started = time.perf_counter()
        lock = self._device_locks[stripe]
        try:
            async with self._admission.before_submit():
                await lock.acquire()
        except TimeoutError:
            return BatchOutcome((), (), "Kafka shutdown before device ownership")
        release_lock = True
        try:
            lock_seconds = time.perf_counter() - lock_started
            metadata_seconds = 0.0
            producer = self._producer
            if producer is None or self._closing:
                return BatchOutcome((), (), "Kafka output is not connected")
            if not payloads:
                return BatchOutcome((), ())

            try:
                partition = self._partition_cache.get(key)
                if partition is None:
                    metadata_started = time.perf_counter()
                    try:
                        async with self._admission.before_submit():
                            await asyncio.wait_for(
                                producer.client._wait_on_metadata(self._topic),
                                timeout=self._timeout_ms / 1000,
                            )
                    finally:
                        metadata_seconds += time.perf_counter() - metadata_started
                    partition = producer._partition(self._topic, None, key, None, key, None)
                    self._partition_cache[key] = partition
                    if len(self._partition_cache) > 10000:
                        self._partition_cache.popitem(last=False)
                elif key in self._partition_cache:
                    self._partition_cache.move_to_end(key)
            except Exception as exc:
                self._partition_cache.pop(key, None)
                return BatchOutcome((), (), f"Kafka partition unavailable: {exc}")

            if self._closing or producer is not self._producer:
                self._partition_cache.pop(key, None)
                return BatchOutcome((), (), "Kafka output is not connected")
            result: asyncio.Future[BatchOutcome] = asyncio.get_running_loop().create_future()
            request = _KafkaWrite(key, payloads, result, time.perf_counter())
            queue = self._partition_queues.setdefault(partition, [])
            queue.append(request)
            if partition not in self._partition_workers:
                task = asyncio.create_task(self._drain_partition(partition, producer))
                self._partition_workers[partition] = task
                task.add_done_callback(self._observe_worker)

            try:
                outcome = await asyncio.shield(result)
            except asyncio.CancelledError:
                # The native write still owns the device until its result settles.
                # The quota layer separately quarantines cancelled native I/O.
                if not result.done():
                    result.add_done_callback(lambda _result: lock.release())
                    release_lock = False
                raise

            stages = outcome.kafka_stage_seconds
            assert stages is not None
            return replace(
                outcome,
                kafka_stage_seconds=(lock_seconds, metadata_seconds, stages[2], stages[3]),
            )
        finally:
            if release_lock:
                lock.release()

    def _observe_worker(self, task: asyncio.Task[None]) -> None:
        """Fail closed on unexpected dispatcher or settlement termination."""
        if task.cancelled() or task.exception() is not None:
            self._closing = True

    def _settlement_finished(self, task: asyncio.Task[None]) -> None:
        self._settlements.discard(task)
        self._observe_worker(task)

    async def _drain_partition(self, partition: int, producer: Any) -> None:
        """Submit ready writes in FIFO order, without waiting for earlier ACKs."""
        queue = self._partition_queues[partition]
        try:
            while queue:
                # A full native Builder should not wait through the linger
                # window. Smaller waves still coalesce cross-device records.
                # Include conservative per-record framing overhead: the actual
                # BatchBuilder remains authoritative for exact capacity.
                queued_bytes = sum(
                    len(request.key) + len(payload) + 64
                    for request in queue
                    for payload in request.payloads
                )
                if queued_bytes < self._max_batch_size:
                    await asyncio.sleep(self._linger_ms / 1000)
                requests = queue[:]
                queue.clear()
                try:
                    pending, error = await self._submit_group(partition, producer, requests)
                    task = asyncio.create_task(
                        self._settle_group(requests, pending, error, partition)
                    )
                    self._settlements.add(task)
                    task.add_done_callback(self._settlement_finished)
                except BaseException:
                    # An unexpected abort is not evidence of successful I/O.
                    self._closing = True
                    for request in requests:
                        request.result.cancel()
                    raise
        finally:
            for request in queue:
                request.result.cancel()
            del self._partition_queues[partition]
            del self._partition_workers[partition]

    async def _submit_builder(
        self,
        producer: Any,
        partition: int,
        builder: Any,
        members: list[_KafkaSlice],
        pending: list[_KafkaConfirmation],
    ) -> None:
        """Submit one physical Builder and retain every source slice it owns."""
        # 上游验代之后仍可能经历额度等待、设备锁和分区合批。
        # 只限时只读探测。已入队的其他物理批次继续由原 Future 结算。
        if self._admission.frozen:
            raise _NotEnqueuedError("Kafka shutdown before final probe")
        if self._verified_epoch is not None:
            try:
                async with self._admission.before_submit(), asyncio.timeout(2.0):
                    epoch = await self.topic_identity()
                if epoch != self._verified_epoch or producer is not self._producer:
                    raise RuntimeError("Kafka generation mismatch before enqueue")
            except Exception as exc:
                members[0][0].failed_attempts += 1
                raise _NotEnqueuedError(f"Kafka final preflight failed: {exc}") from exc
        # 已知无路由时尚未提交，等待下一次源投递，不占用原生序列号。
        leader_for = getattr(producer.client.cluster, "leader_for_partition", None)
        if leader_for is not None:
            tp = import_module("aiokafka").TopicPartition(self._topic, partition)
            if leader_for(tp) in (None, -1):
                members[0][0].failed_attempts += 1
                self._refresh_metadata(producer)
                raise _NotEnqueuedError(f"Kafka leader unavailable partition={partition}")
        if self._admission.frozen:
            raise _NotEnqueuedError("Kafka shutdown before producer handoff")
        builder.close()
        submitted_at = time.perf_counter()
        try:
            confirmation = await producer.send_batch(builder, self._topic, partition=partition)
        except Exception as exc:
            members[0][0].failed_attempts += 1
            # aiokafka 0.14 的 add_batch 在等待空槽超时后未入队；
            # 已返回 Future 的同名异常仍属未知，不得走这条重试路径。
            errors = import_module("aiokafka.errors")
            if isinstance(
                exc,
                errors.KafkaTimeoutError
                | errors.ProducerClosed
                | errors.UnknownTopicOrPartitionError
                | errors.TopicAuthorizationFailedError,
            ):
                raise _NotEnqueuedError(
                    f"Kafka batch never entered accumulator: {type(exc).__name__}"
                ) from exc
            raise
        finally:
            now = time.perf_counter()
            for request, _begin, _end in members:
                request.submit_seconds = now - request.enqueued_at
        pending.append((members, confirmation, submitted_at))

    async def _submit_group(
        self,
        partition: int,
        producer: Any,
        requests: list[_KafkaWrite],
    ) -> tuple[list[_KafkaConfirmation], str]:
        """Fill physical Builders across device boundaries in one Partition."""
        pending: list[_KafkaConfirmation] = []
        members: list[_KafkaSlice] = []
        error = ""
        try:
            builder = producer.create_batch()
            for request in requests:
                begin = 0
                for index, payload in enumerate(request.payloads):
                    if builder.append(key=request.key, value=payload, timestamp=None) is not None:
                        continue
                    if index > begin:
                        members.append((request, begin, index))
                    if not members:
                        raise ValueError("Kafka record exceeds configured batch capacity")
                    await self._submit_builder(producer, partition, builder, members, pending)
                    builder = producer.create_batch()
                    members = []
                    begin = index
                    if builder.append(key=request.key, value=payload, timestamp=None) is None:
                        raise ValueError("Kafka record exceeds configured batch capacity")
                members.append((request, begin, len(request.payloads)))
            if members:
                await self._submit_builder(producer, partition, builder, members, pending)
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Kafka submit failed topic=%s partition=%d queued_builders=%d reason=%s",
                self._topic,
                partition,
                len(pending),
                type(exc).__name__,
                exc_info=not isinstance(exc, _NotEnqueuedError),
            )
            error = (
                "PERMANENT_KAFKA_RECORD_TOO_LARGE"
                if isinstance(exc, ValueError)
                and str(exc) == "Kafka record exceeds configured batch capacity"
                else f"Kafka batch not queued: {exc}"
            )
            for request in requests:
                self._partition_cache.pop(request.key, None)
                request.submit_seconds = time.perf_counter() - request.enqueued_at
                if error != "PERMANENT_KAFKA_RECORD_TOO_LARGE" and not isinstance(
                    exc, _NotEnqueuedError
                ):
                    # A failed submission can be uncertain after the broker
                    # accepted bytes but before the client obtained a Future.
                    request.native_unknown = True
        return pending, error

    def _refresh_metadata(self, producer: Any) -> None:
        self._partition_cache.clear()
        try:
            producer.client.force_metadata_update()
        except Exception:
            logging.getLogger(__name__).exception("Kafka metadata refresh failed")

    async def _await_confirmation(self, confirmation: asyncio.Future[Any], partition: int) -> Any:
        """保留原生 Future 所有权，超时只刷新路由，绝不并发提交副本。"""
        delay = max(0.1, self._timeout_ms / 1000)
        while not confirmation.done():
            done, _ = await asyncio.wait({confirmation}, timeout=delay)
            if done:
                break
            producer = self._producer
            if producer is not None:
                self._refresh_metadata(producer)
                logging.getLogger(__name__).warning(
                    "Kafka pending confirmation topic=%s partition=%d workers=%d settlements=%d",
                    self._topic,
                    partition,
                    len(self._partition_workers),
                    len(self._settlements),
                )
            delay = min(10.0, delay * 2)
        return await confirmation

    async def _settle_group(
        self,
        requests: list[_KafkaWrite],
        pending: list[_KafkaConfirmation],
        queue_error: str,
        partition: int,
    ) -> None:
        """Fan physical confirmations out to the original zero-based indexes.

        Count each physical attempt once, on its first source slice. Latency
        weights and delivery indexes always belong to the actual source write.
        """
        try:
            for members, confirmation, submitted_at in pending:
                try:
                    if isinstance(confirmation, asyncio.Future):
                        receipt = await self._await_confirmation(confirmation, partition)
                    else:
                        receipt = await confirmation
                except Exception as exc:
                    members[0][0].failed_attempts += 1
                    logging.getLogger(__name__).exception(
                        "Kafka terminal failure topic=%s partition=%d slices=%d elapsed_ms=%.1f",
                        self._topic,
                        partition,
                        len(members),
                        (time.perf_counter() - submitted_at) * 1000,
                    )
                    deterministic_size = type(exc).__name__ in (
                        "RecordTooLargeError",
                        "MessageSizeTooLargeError",
                    )
                    for request, begin, end in members:
                        if not deterministic_size:
                            request.native_unknown = True
                        request.failures.append(
                            "PERMANENT_KAFKA_RECORD_TOO_LARGE"
                            if deterministic_size
                            else f"Kafka batch [{begin}, {end}) not confirmed: {exc}"
                        )
                else:
                    if self._trace_ack:
                        # 仅记录字节摘要。物理批次的首位点由 Broker 回执提供。
                        logging.getLogger(__name__).info(
                            "Kafka confirmed topic=%s partition=%d base_offset=%s sha256=%s",
                            self._topic,
                            partition,
                            getattr(receipt, "offset", None),
                            ",".join(
                                hashlib.sha256(payload).hexdigest()
                                for member, start, stop in members
                                for payload in member.payloads[start:stop]
                            ),
                        )
                    members[0][0].successful_attempts += 1
                    latency_ms = (time.perf_counter() - submitted_at) * 1000
                    for request, begin, end in members:
                        request.delivered.extend(range(begin, end))
                        request.latency_weights.append((latency_ms, end - begin))

            now = time.perf_counter()
            for request in requests:
                if queue_error and len(request.delivered) < len(request.payloads):
                    request.failures.append(queue_error)
                indexes = tuple(request.delivered)
                request.result.set_result(
                    BatchOutcome(
                        delivered=indexes,
                        settled=indexes,
                        error="; ".join(request.failures),
                        successful_attempts=request.successful_attempts,
                        failed_attempts=request.failed_attempts,
                        successful_latency_weights=tuple(request.latency_weights),
                        kafka_stage_seconds=(
                            0.0,
                            0.0,
                            request.submit_seconds,
                            max(0.0, now - request.enqueued_at - request.submit_seconds),
                        ),
                        native_unknown=request.native_unknown,
                    )
                )
        finally:
            # Never turn an unexpectedly aborted settlement into a negative ACK.
            # Cancellation propagates to the native quota's quarantine path.
            for request in requests:
                if not request.result.done():
                    request.result.cancel()


class _RegisterImage:
    """Single event-loop-owned register image, atomically replaced per batch."""

    def __init__(
        self,
        *,
        points: tuple[tuple[str, str, str, str], ...],
        value_start: int,
        quality_start: int,
    ) -> None:
        self._positions = {key: idx for idx, key in enumerate(points)}
        if len(self._positions) != len(points):
            raise ValueError("duplicate Modbus source point")
        self._values: dict[int, int] = {}
        self._valid: set[int] = set()
        self._last: dict[int, tuple[datetime, str]] = {}
        self._expires: dict[int, float] = {}
        self._value_start, self._quality_start = value_start, quality_start
        self._width = len(points)

    def update(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        pending: dict[int, int] = {}
        confirmed_versions: dict[int, tuple[datetime, str]] = {}
        expiration_times: dict[int, float] = {}
        delivered: list[int] = []
        settled: list[int] = []
        permanent: list[int] = []
        errors: list[str] = []
        for offset, sample in enumerate(samples):
            key = (
                sample.wind_farm_id,
                sample.collector_id,
                sample.device_id,
                sample.point_id,
            )
            index = self._positions.get(key)
            if index is None:
                errors.append(f"Modbus point not mapped: {key}")
                continue
            prior = confirmed_versions.get(index, self._last.get(index))
            if prior is not None:
                old_time, old_id = prior
                if sample.sample_time < old_time:
                    # Historical/out-of-order sample must not roll back the image.
                    settled.append(offset)
                    continue
                if sample.sample_time == old_time and sample.sample_id == old_id:
                    # A duplicate is confirmed only while the register image
                    # is still readable. Never count an expired image as output.
                    expires = expiration_times.get(index, self._expires.get(index, 0.0))
                    if datetime.now(UTC).timestamp() < expires:
                        delivered.append(offset)
                    settled.append(offset)
                    continue
                if sample.sample_time == old_time:
                    # 同一时标的身份冲突可确定拒绝。保留原镜像，不把冲突记为交付。
                    settled.append(offset)
                    permanent.append(offset)
                    errors.append(f"Modbus conflicting identity for sample time: {key}")
                    continue
            if sample.quality not in {"good", "bad", "uncertain"}:
                errors.append(f"Modbus quality is not representable: {key}")
                continue
            if (
                isinstance(sample.value, bool)
                or not isinstance(sample.value, int | float)
                or not math.isfinite(sample.value)
            ):
                errors.append(f"Modbus float32 requires finite numeric sample: {key}")
                continue
            try:
                binary = struct.pack(">f", sample.value)
            except (ValueError, OverflowError, struct.error) as exc:
                errors.append(f"Modbus float32 invalid at {key}: {exc}")
                continue
            if (
                sample.max_staleness_ms is not None
                and datetime.now(UTC).timestamp()
                >= sample.sample_time.timestamp() + sample.max_staleness_ms / 1000
            ):
                settled.append(offset)
                continue
            high, low = struct.unpack(">HH", binary)
            value_address = self._value_start + index * 2
            pending[value_address] = high
            pending[value_address + 1] = low
            pending[self._quality_start + index] = {
                "good": 0,
                "bad": 1,
                "uncertain": 2,
            }[sample.quality]
            confirmed_versions[index] = (sample.sample_time, sample.sample_id)
            expiration_times[index] = (
                sample.sample_time.timestamp() + (sample.max_staleness_ms or 1) / 1000
            )
            delivered.append(offset)
            settled.append(offset)
        # No await within the register image update: readers see one entire batch.
        self._values.update(pending)
        self._valid.update(pending)
        self._last.update(confirmed_versions)
        self._expires.update(expiration_times)
        confirmed = tuple(delivered)
        return BatchOutcome(
            delivered=confirmed,
            settled=tuple(settled),
            permanent=tuple(permanent),
            error="; ".join(errors),
        )

    def read(self, address: int, count: int) -> list[int] | None:
        if count <= 0 or not (
            self._value_start <= address
            and address + count <= self._value_start + self._width * 2
            or self._quality_start <= address
            and address + count <= self._quality_start + self._width
        ):
            return None
        now = datetime.now(UTC).timestamp()
        for offset in range(address, address + count):
            if offset not in self._valid:
                return None
            if self._value_start <= offset < self._value_start + self._width * 2:
                index = (offset - self._value_start) // 2
            else:
                index = offset - self._quality_start
            if now >= self._expires.get(index, 0.0):
                return None
        return [self._values[offset] for offset in range(address, address + count)]


class _ModbusContext(ModbusServerContext):
    """A pymodbus-compatible context that refuses every external write."""

    def __init__(self, image: _RegisterImage, unit_id: int) -> None:
        # PyModbus 3.15 requires these attributes to route custom server contexts.
        # They are current upstream API fields, not a wind-hub legacy adapter.
        self.simdevices: list[Any] = []
        self.old_simulator = True
        self._image = image
        self._unit_id = unit_id

    async def async_getValues(
        self,
        device_id: int,
        func_code: int,
        address: int,
        count: int = 1,
    ) -> Any:
        from pymodbus.constants import ExcCodes

        if device_id != self._unit_id:
            return ExcCodes.ILLEGAL_ADDRESS
        if func_code != 3:
            return ExcCodes.ILLEGAL_FUNCTION
        values = self._image.read(address, count)
        return values if values is not None else ExcCodes.ILLEGAL_ADDRESS

    async def async_setValues(
        self,
        device_id: int,
        func_code: int,
        address: int,
        values: list[int] | list[bool],
    ) -> Any:
        from pymodbus.constants import ExcCodes

        return ExcCodes.ILLEGAL_FUNCTION

    def device_ids(self) -> list[int]:
        return [self._unit_id]


class _ModbusServerPort(Protocol):
    """Typed boundary for the supported pymodbus async server lifecycle."""

    async def serve_forever(self, *, background: bool) -> None: ...
    async def shutdown(self) -> None: ...


class ModbusOutput:
    """Read-only Modbus TCP Server: confirmed delivery means image update only."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        unit_id: int,
        points: tuple[tuple[str, str, str, str], ...],
        value_start: int,
        quality_start: int,
    ) -> None:
        self._address = host, port
        self._image = _RegisterImage(
            points=points,
            value_start=value_start,
            quality_start=quality_start,
        )
        self._context = _ModbusContext(self._image, unit_id)
        self._server: _ModbusServerPort | None = None

    async def open(self) -> None:
        if self._server is not None:
            return
        from pymodbus.server import ModbusTcpServer

        server = cast(
            _ModbusServerPort,
            ModbusTcpServer(self._context, address=self._address),
        )
        try:
            await server.serve_forever(background=True)
        except Exception:
            await server.shutdown()
            raise
        self._server = server

    async def close(self) -> None:
        server = self._server
        if server is not None:
            await server.shutdown()
            self._server = None

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        started = time.perf_counter()
        result = self._image.update(samples)
        if not result.delivered:
            return result
        return replace(
            result,
            successful_attempts=1,
            successful_latencies_ms=((time.perf_counter() - started) * 1000,),
        )
