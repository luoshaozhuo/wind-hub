"""固定帧头比较与设备级流水写入。"""

from __future__ import annotations

import asyncio
import math
import time
from typing import Any, cast

from contracts.acquisition_frame import origin
from contracts.ordered_values import micros
from contracts.redis_frame import HEADER_SIZE, Cell, Frame, decode, pack
from core.infrastructure.redis_wire import DEVICE_GATE, read_bulk, redis_command
from core.infrastructure.redis_wire import merge as merge
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.domain.value_objects.outcome import BatchOutcome
from sink_service.infrastructure.adapters.outbound.realtime_adapters import (
    RedisBatchOutcome,
    RedisOutput,
)


def _as_frame(x: DeliveryPoint) -> Frame:
    if x.frame is not None:
        return x.frame
    if not x.redis_delivery or not x.max_staleness_ms:
        raise ValueError("缺少分发或有效期")
    at = micros(x.sample_time)
    expiry = at // 1000 + x.max_staleness_ms
    index = int(x.sample_id.removeprefix(x.batch_id + "."))
    q = "bad" if x.value is None and x.quality == "good" else x.quality
    c = Cell(
        x.point_id,
        index,
        x.business_point_id,
        x.unit,
        x.value,
        cast(Any, q),
        micros(x.source_time) if x.source_time else None,
        at,
        micros(x.publish_time),
        expiry,
        at,
        expiry,
    )
    f = Frame(
        x.redis_delivery,
        x.wind_farm_id,
        x.collector_id,
        x.task_id,
        x.device_id,
        x.point_table_id,
        cast(Any, x.data_level),
        (c,),
    )
    if x.batch_id != origin(f.route(), at) or x.sample_id != f"{x.batch_id}.{index}" or index < 0:
        raise ValueError("采集标识不一致")
    return f


class DeviceOutput(RedisOutput):
    """固定头在服务端原子裁决，异常列重读后按原帧头提交。"""

    def __init__(
        self,
        *,
        target_id: str,
        generation: str = "",
        shard_index: int = 0,
        members: frozenset[tuple[str, str]] = frozenset(),
        **settings: Any,
    ) -> None:
        super().__init__(**settings)
        if not target_id:
            raise ValueError("缺少物理目标身份")
        self._owner_key = f"{self._namespace}:__owner__:{target_id}"
        self._generation = generation
        self._root = self._owner_key
        self._members = members
        if generation:
            if not members or not 0 <= shard_index < 256 or len(generation) != 32:
                raise ValueError("非法分片凭据")
            self._owner_key += f":{generation}:{shard_index}"
        elif members or shard_index:
            raise ValueError("缺失代次")
        self._activated = False

    async def _connect(self) -> None:
        self._script = b""
        await super()._connect()
        reader, writer = self._reader, self._writer
        assert reader and writer
        try:
            async with asyncio.timeout(self._timeout):
                # 新目标实例接管写入权，旧实例重连只能续用自己的所有权。
                mode = ("NX",) if self._activated else ()
                self._activated = True
                writer.write(
                    redis_command(
                        "SET", self._owner_key, self._session_key, "PX", "86400000", *mode
                    )
                    + redis_command("GET", self._owner_key)
                )
                await writer.drain()
                if await reader.readline() not in (b"+OK\r\n", b"$-1\r\n"):
                    raise ConnectionError("Redis 目标激活失败")
                if await read_bulk(reader) != self._session_key.encode():
                    raise ValueError("物理目标已由新实例接管")
                await self._load(reader, writer)
        except BaseException:
            self._writer = self._reader = None
            writer.transport.abort()
            raise

    async def _load(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(redis_command("SCRIPT", "LOAD", DEVICE_GATE))
        await writer.drain()
        sha = await read_bulk(reader)
        if not sha or len(sha) != 40:
            raise ConnectionError("Redis 写入保护未加载")
        self._script = sha

    async def _commit(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        groups: dict[str, list[tuple[int, Frame]]],
        count: int,
    ) -> list[int]:
        codes = [0] * count
        # 多个局部更新先在本地按原顺序合并，服务端按原帧头原子比较。
        waiting: dict[str, bytes | None] = dict.fromkeys(groups)
        for _ in range(4):
            now = time.time_ns() // 1000000
            chunks: list[list[str]] = []
            payload: dict[str, tuple[bytes, bytes, str]] = {}
            size = 0
            for key, raw in waiting.items():
                items = groups[key]
                if raw is None and len(items) == 1 and items[0][1].block:
                    value = items[0][1]
                    assert value.block
                    expiry = value.block.expiry
                    codes[items[0][0]] = 1
                else:
                    current = decode(raw, key) if raw else None
                    dirty = False
                    expiry = self._valid_to
                    for index, frame in items:
                        updated, code = merge(current, frame, now)
                        codes[index] = code
                        if code == 1:
                            current = updated
                            dirty = True
                            expiry = min(
                                expiry, frame.block.expiry if frame.block else frame.cells[0].until
                            )
                    if not dirty or not current:
                        continue
                    value = current
                data = pack(value)
                if not chunks or len(chunks[-1]) >= 16 or size + len(data) > 131072:
                    chunks.append([])
                    size = 0
                chunks[-1].append(key)
                size += len(data)
                payload[key] = (data, raw[:HEADER_SIZE] if raw else b"", str(expiry))
            if not chunks:
                return codes
            commands = []
            for keys in chunks:
                args = [v for k in keys for v in payload[k]]
                commands.append(
                    redis_command(
                        "EVALSHA",
                        self._script,
                        str(len(keys) + 2 + bool(self._generation)),
                        self._session_key,
                        self._owner_key,
                        *((self._root,) if self._generation else ()),
                        *keys,
                        self._token,
                        str(self._valid_from),
                        str(self._valid_to),
                        self._generation,
                        *args,
                    )
                )
            if not self._authorized():
                raise ValueError("Redis 授权已过期")
            writer.write(b"".join(commands))
            await writer.drain()
            retry: dict[str, bytes | None] = {}
            reload_script = False
            for keys in chunks:
                answer = await reader.readline()
                if answer.startswith(b"-NOSCRIPT "):
                    reload_script = True
                    for key in keys:
                        retry[key] = waiting[key]
                    continue
                if answer != f"*{len(keys)}\r\n".encode():
                    raise ConnectionError("设备归属或应答异常")
                for key in keys:
                    row = await reader.readline()
                    if row.startswith(b"$"):
                        n = int(row[1:])
                        if n == -1:
                            retry[key] = None
                        else:
                            if not HEADER_SIZE < n <= 1048576:
                                raise ConnectionError("冲突帧过大")
                            buf = await reader.readexactly(n + 2)
                            if buf[-2:] != b"\r\n":
                                raise ConnectionError("冲突帧截断")
                            retry[key] = buf[:-2]
                    elif row in (b":1\r\n", b":2\r\n", b":0\r\n", b":-1\r\n"):
                        code = int(row[1:])
                        for index, _frame in groups[key]:
                            if codes[index] == 1:
                                codes[index] = code
                    else:
                        raise ConnectionError("无法确认设备写入")
            if not retry:
                return codes
            if reload_script:
                await self._load(reader, writer)
            waiting = retry
        raise RuntimeError("设备帧版本冲突未收束")

    async def write_window(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        if not 1 <= len(samples) <= 1000:
            raise ValueError("无效窗口")
        groups: dict[str, list[tuple[int, Frame]]] = {}
        try:
            for i, item in enumerate(samples):
                f = _as_frame(item)
                if self._generation and (f.farm, f.device) not in self._members:
                    raise ValueError("越界分片")
                if (
                    not f.width
                    or (
                        f.block
                        and any(
                            isinstance(v, float) and not math.isfinite(v) for v in f.block.values
                        )
                    )
                    or any(
                        isinstance(c.value, float) and not math.isfinite(c.value) for c in f.cells
                    )
                ):
                    raise ValueError("非法设备列")
                groups.setdefault(f.key(self._namespace), []).append((i, f))
        except ValueError as exc:
            return BatchOutcome((), (), str(exc), failed_attempts=1)
        async with self._lock:
            if not self._writer:
                try:
                    await self._connect()
                except Exception as exc:
                    return BatchOutcome((), (), str(exc), failed_attempts=1)
            reader, writer = self._reader, self._writer
            assert reader and writer
            start = time.monotonic()
            try:
                async with asyncio.timeout(self._timeout):
                    codes = await self._commit(reader, writer, groups, len(samples))
            except (Exception, asyncio.CancelledError) as exc:
                self._reader = self._writer = None
                writer.transport.abort()
                if isinstance(exc, asyncio.CancelledError):
                    raise
                return BatchOutcome(
                    (), (), str(exc) or type(exc).__name__, failed_attempts=1, native_unknown=True
                )
            ok = tuple(i for i, c in enumerate(codes) if c > 0)
            conflicts = tuple(i for i, c in enumerate(codes) if c == -1)
            return RedisBatchOutcome(
                ok,
                tuple(range(len(samples))),
                "Redis CAS conflict" if conflicts else "",
                successful_attempts=1,
                successful_latencies_ms=((time.monotonic() - start) * 1000,),
                permanent=tuple(i for i, c in enumerate(codes) if c <= 0),
                conflicts=conflicts,
            )
