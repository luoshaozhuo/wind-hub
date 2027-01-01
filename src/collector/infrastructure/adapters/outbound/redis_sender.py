"""按设备静态绑定目标持久连接，直接写入，正常定长帧抑制应答，独立校验写权。"""

from __future__ import annotations

import asyncio
import json
import math
import time
from collections import deque
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import Any, cast
from uuid import uuid4

from collector.application.batch_builder import PackedFrame
from collector.application.telemetry import CollectorTelemetry
from contracts import configuration_pb2 as pb
from contracts.ordered_values import micros
from contracts.redis_frame import HEADER_SIZE, Block, Cell, Frame, Layout, device_key
from contracts.scalar_codec import decode_scalar
from core.application.sample_columns import SampleColumns
from core.configuration.projection import bind_projection
from core.configuration.redis_layout import definition
from core.domain import DataType
from core.domain.business_projection import HistoricalPointTable
from core.infrastructure.redis_wire import DEVICE_GATE, merge, read_bulk
from core.infrastructure.redis_wire import redis_command as cmd
from core.infrastructure.secrets import resolve_secret

from .dispatch import Limits

_SKIP = cmd("CLIENT", "REPLY", "SKIP")


@dataclass(slots=True)
class Slot:
    layout: Layout
    key: str
    table: HistoricalPointTable | None
    multiple: int
    interval: int
    direct: tuple[type[float] | type[bool] | None, ...] = ()
    stamp: int = 0
    prefix: bytes = b""
    shared_numeric: bool = False

    def __post_init__(self) -> None:
        """仅对等比例、同单位且类型完全一致的列省略逐点业务转换。"""
        self.shared_numeric = (
            self.layout.d.level == "protocol" and self.layout.d.types.count("d") == self.layout.n
        )
        if self.table:
            ops: list[type[float] | type[bool] | None] = []
            for name in self.layout.fields.names:
                point = self.table.table.points[name]
                bp = self.table.business_points[point.business_point_id]
                unit = bp.standard_unit
                identity = (
                    point.scale == 1
                    and point.offset == 0
                    and point.source_unit == unit
                    and unit.scale_to_base == 1
                    and unit.offset_to_base == 0
                )
                ops.append(
                    (
                        float
                        if bp.data_type is DataType.FLOAT64
                        else bool
                        if bp.data_type is DataType.BOOL
                        else None
                    )
                    if identity
                    else None
                )
            self.direct = tuple(ops)

    def validate(self, b: PackedFrame, columns: SampleColumns) -> None:
        d = self.layout.d
        if (
            b.layout.point_table_id != d.table
            or b.device_id != d.device
            or b.task_id != d.task
            or b.layout.collector != d.collector
            or b.layout.farm != d.farm
            or b.wind_farm_id != d.farm
            or b.route != self.layout.route
        ):
            raise ValueError("设备帧来源不符")
        if b.layout.names != columns.names:
            raise ValueError("采集列不匹配")

    def project(self, b: PackedFrame, columns: SampleColumns) -> Frame:
        self.validate(b, columns)
        d = self.layout.d
        at = micros(b.sample_time)
        c = d.fields
        expiry = at // 1000 + 500
        pub = b.published_us
        if (
            d.level == "protocol"
            and b.layout.names == c.names
            and columns.qualities.count("good") == len(c.names)
            and None not in columns.values
        ):
            # 同源协议列直接冻结一次，不重解历史载荷。
            return Frame(
                d.delivery,
                d.farm,
                d.collector,
                d.task,
                d.device,
                d.table,
                d.level,
                (),
                Block(
                    self.layout.schema,
                    tuple(columns.values),
                    at,
                    pub,
                    expiry,
                    (at,) * len(c.names)
                    if columns.source.count(b.sample_time) == len(c.names)
                    else tuple(micros(t) if t else None for t in columns.source),
                ),
            )
        values = []
        sources = []
        quality = []
        for j, (name, i) in enumerate(zip(c.names, c.indexes, strict=True)):
            if b.layout.names[i] != name:
                raise ValueError("测点顺序不符")
            v = columns.values[i]
            if self.table and v is not None and type(v) is not self.direct[j]:
                v = self.table.project_value(name, v)
            elif d.level == "raw":
                data = columns.raw[i]
                start = columns.starts[i]
                v = data[start : start + columns.sizes[i]].hex() if data else None
            values.append(v)
            sources.append(micros(t) if (t := columns.source[i]) else None)
            q = columns.qualities[i]
            quality.append("bad" if q == "good" and v is None else q)
        if all(q == "good" for q in quality):
            block = Block(
                self.layout.schema,
                tuple(values),
                at,
                pub,
                expiry,
                tuple(sources) if any(sources) else None,
            )
            cells: tuple[Cell, ...] = ()
        else:
            block = None
            cells = tuple(
                Cell(
                    name,
                    c.indexes[j],
                    c.business[j],
                    c.units[j],
                    values[j],
                    cast(Any, quality[j]),
                    sources[j],
                    at,
                    pub,
                    expiry,
                    at,
                    expiry,
                )
                for j, name in enumerate(c.names)
            )
        return Frame(
            d.delivery, d.farm, d.collector, d.task, d.device, d.table, d.level, cells, block
        )


@dataclass(slots=True)
class Link:
    index: int
    capacity: int
    pending: deque[tuple[int, Slot, Frame, int, bool]]
    wake: asyncio.Event
    writer: asyncio.StreamWriter | None = None
    used: int = 0
    keys: tuple[str, ...] = ()
    submitted: int = 0
    checked: int = 0
    requested: int = 0
    barrier: asyncio.Event = field(default_factory=asyncio.Event)


class RedisSender:
    """冻结代内的单目标写入者。同一设备各任务共享连接。"""

    def __init__(
        self,
        response: pb.ServiceRuntimeConfigResponse,
        target: pb.RuntimeSinkTarget,
        limits: Limits,
        telemetry: CollectorTelemetry,
    ) -> None:
        cfg = response.collector
        settings = {f.column: decode_scalar(f.value) for f in target.target_parameters}
        self.host = target.hostname or target.ip
        self.port = target.port
        self.timeout = int(settings["write_timeout_ms"]) / 1000
        self.db = int(settings["db_index"])
        prefix = str(settings["key_prefix"])
        if (
            not target.enabled
            or target.target_type != "redis"
            or not self.host
            or not self.port
            or not prefix
            or self.db < 0
            or self.timeout <= 0
        ):
            raise ValueError("Redis 目标无效")
        self.limits = limits
        self.telemetry = telemetry
        self.counts: dict[str, int] = {}
        self.session = prefix + ":__wh_session__:" + uuid4().hex
        self.owner = prefix + ":__owner__:" + target.id + ":" + cfg.service.service_id
        self.activated = False
        self.revoked = False
        self.token = uuid4().hex
        self.sha = b""
        self.routes: dict[tuple[str, str], list[int]] = {}
        self.slots: list[Slot] = []
        deliveries = tuple(d for d in cfg.redis_sources if d.sink_id == target.id)
        by_id = {d.task_id: d for d in deliveries}
        if not deliveries or len(by_id) != len(deliveries):
            raise ValueError("分发身份冲突")
        self.first, self.last, credential = _grant(response, target.id, set(by_id), self.db, prefix)
        self.credential = resolve_secret(credential)
        tables: dict[str, HistoricalPointTable] = {}
        for origin in deliveries:
            if (
                origin.collector_id != cfg.service.service_id
                or origin.farm_id != cfg.farm.farm_id
                or not origin.interval_ms
                or not origin.devices
            ):
                raise ValueError("非法采集来源")
            for device in origin.devices:
                d = definition(
                    origin.task_id,
                    origin.farm_id,
                    origin.collector_id,
                    origin.task_id,
                    device.device_id,
                    origin.point_table,
                    origin.source_point_group,
                    "all",
                    origin.data_level,
                )
                if d.level == "business" and d.table not in tables:
                    tables[d.table] = bind_projection(
                        device, origin.point_table, response.config_hash, d.table
                    )
                if (d.task, d.device) in self.routes:
                    raise ValueError("重复实时设备槽")
                self.routes[(d.task, d.device)] = [len(self.slots)]
                self.slots.append(
                    Slot(
                        Layout(d),
                        device_key(prefix, d.farm, d.collector, d.device, d.task),
                        tables.get(d.table) if d.level == "business" else None,
                        1,
                        origin.interval_ms,
                    )
                )
        for slot in self.slots:
            # 预编译 RESP 参数，脚本摘要在重连时由 Redis 提供。
            fields = cmd(
                "3",
                self.session,
                self.owner,
                slot.key,
                self.token,
                str(self.first),
                str(self.last),
                "",
            )
            slot.prefix = fields[fields.index(b"\r\n") :]
        self.devices = sorted({device for _, device in self.routes})
        self.links: list[Link] = []
        self.bound: list[Link] = []
        self.group: asyncio.TaskGroup | None = None
        self.workers: dict[int, asyncio.Task[None]] = {}
        self._bind(limits)
        self.used = self.inflight = self.live = 0
        self.connected = False
        self.idle = asyncio.Event()
        self.idle.set()
        self.initialized = asyncio.Event()
        self.stop = asyncio.Event()

    def _bind(self, limits: Limits) -> None:
        count = max(1, math.ceil(Decimal(str(limits.redis_connection_ratio)) * len(self.devices)))
        extra = limits.redis_inflight_requests - len(self.slots)
        if extra < 0:
            raise ValueError("redis_inflight_requests 小于同步采集槽数")
        self.links = self.links[:count]
        for i in range(len(self.links), count):
            self.links.append(Link(i, 0, deque(), asyncio.Event()))
        assigned = {d: self.links[i % count] for i, d in enumerate(self.devices)}
        self.bound = [assigned[slot.layout.d.device] for slot in self.slots]
        for link in self.links:
            link.capacity = extra // count + int(link.index < extra % count)
        groups: list[list[str]] = [[] for _ in self.links]
        for link, slot in zip(self.bound, self.slots, strict=True):
            link.capacity += 1
            groups[link.index].append(slot.key)
        for link, keys in zip(self.links, groups, strict=True):
            link.keys = tuple(keys)

    async def resize(self, ratio: float) -> None:
        """由配置控制方在设备暂停、无在途帧的切换点串行调用。"""
        group = self.group
        if group is None or not self.connected or self.inflight or self.revoked:
            raise RuntimeError("连接池未就绪或存在未决帧")
        limits = replace(self.limits, redis_connection_ratio=ratio)
        old = len(self.links)
        self._bind(limits)
        self.limits = limits
        if len(self.links) == old:
            return
        self.connected = False
        removed = [self.workers.pop(i) for i in range(len(self.links), old)]
        for task in removed:
            task.cancel()
        if removed:
            await asyncio.gather(*removed, return_exceptions=True)
            self.connected = not self.revoked and self.live == len(self.links)
        for link in self.links[old:]:
            self.workers[link.index] = group.create_task(self._link(link))

    def _count(self, key: str, n: int = 1) -> None:
        self.counts[key] = self.counts.get(key, 0) + n
        self.telemetry.increment("collector.redis." + key, n)

    def offer(self, b: PackedFrame, columns: SampleColumns) -> None:
        for i in self.routes.get((b.task_id, b.device_id), ()):
            slot = self.slots[i]
            stamp = micros(b.sample_time)
            if stamp < slot.stamp:
                self._count("out_of_order")
                continue
            if slot.multiple > 1 and stamp // (slot.interval * 1000) % slot.multiple:
                continue
            slot.stamp = stamp
            try:
                layout = slot.layout
                if (
                    slot.shared_numeric
                    and b.layout.names == layout.fields.names
                    and columns.qualities.count("good") == layout.n
                    and tuple(map(type, columns.values)) == layout.types
                ):
                    slot.validate(b, columns)
                    data = layout.encode_numeric(
                        stamp,
                        b.published_us,
                        columns.source,
                        b.sample_time,
                        memoryview(b.payload)[-layout.values.size :],
                    )
                    self._submit(self.bound[i], slot, data, stamp)
                else:
                    self._submit(self.bound[i], slot, slot.project(b, columns), stamp)
            except (ValueError, TypeError, KeyError, IndexError, OverflowError):
                self._count("invalid")

    def _submit(
        self,
        link: Link,
        slot: Slot,
        value: Frame | bytes,
        stamp: int,
        old: bytes = b"",
    ) -> None:
        w = link.writer
        if w is not None and w.is_closing():
            link.wake.set()
        if self.revoked or w is None or w.is_closing():
            self._count("blocked")
            return
        expiry = stamp // 1000 + 500
        if expiry <= time.time_ns() // 1000000:
            self._count("expired")
            return
        data = value if isinstance(value, bytes) else slot.layout.encode(value)
        direct = isinstance(value, bytes) or (
            value.block is not None and slot.layout.fixed and not old
        )
        if direct:
            deadline = str(expiry).encode()
            packet = b"".join(
                (
                    _SKIP,
                    b"*13\r\n$7\r\nEVALSHA\r\n$40\r\n",
                    self.sha,
                    slot.prefix,
                    b"$",
                    str(len(data)).encode(),
                    b"\r\n",
                    data,
                    b"\r\n$0\r\n\r\n$",
                    str(len(deadline)).encode(),
                    b"\r\n",
                    deadline,
                    b"\r\n",
                )
            )
        else:
            packet = cmd(
                "EVALSHA",
                self.sha,
                "3",
                self.session,
                self.owner,
                slot.key,
                self.token,
                str(self.first),
                str(self.last),
                "",
                data,
                old[:HEADER_SIZE],
                str(expiry),
            )
        n = len(packet)
        if n > self.limits.redis_inflight_bytes:
            self._count("oversize")
            return
        buffered = w.transport.get_write_buffer_size()
        if (
            buffered >= w.transport.get_write_buffer_limits()[1]
            or (buffered + n > self.limits.redis_inflight_bytes // len(self.links))
            or (
                not direct
                and (
                    self.inflight >= self.limits.redis_inflight_requests
                    or len(link.pending) >= link.capacity
                    or self.used + n > self.limits.redis_inflight_bytes
                )
            )
        ):
            self._count("backpressure")
            return
        try:
            w.write(packet)
        except (OSError, RuntimeError):
            self._count("write_errors")
            w.transport.abort()
            link.wake.set()
            return
        if direct:
            link.submitted += 1
            self._count("submitted")
            return
        assert isinstance(value, Frame)
        link.pending.append((n, slot, value, stamp, bool(old)))
        self.used += n
        link.used += n
        self.inflight += 1
        self.idle.clear()
        link.wake.set()
        self._count("submitted")

    async def drain(self) -> None:
        await self.idle.wait()
        # 仅用于显式排空。常规提交不等待屏障，屏障不产生成功计数。
        for link in self.links:
            link.requested = link.submitted
            if link.checked < link.requested:
                link.wake.set()
        for link in self.links:
            target = link.requested
            while link.checked < target:
                if self.revoked or link.writer is None:
                    # 撤权或断连后没有可继续排空的实时流，不能妨碍可靠停机。
                    self._count("barrier_unavailable")
                    break
                link.barrier.clear()
                await link.barrier.wait()

    async def _open(self, reader: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        """首次激活取得目标所有权，断线后只能确认同一持有人。"""
        commands = []
        if self.credential:
            if self.credential.lstrip().startswith("{"):
                identity = json.loads(self.credential)
                commands.append(cmd("AUTH", identity["username"], identity["password"]))
            else:
                commands.append(cmd("AUTH", self.credential))
        if self.db:
            commands.append(cmd("SELECT", str(self.db)))
        for command in commands:
            w.write(command)
            await w.drain()
            if await reader.readline() != b"+OK\r\n":
                raise ConnectionError("Redis 认证或选库失败")
        if not self.first <= time.time_ns() // 1000000 < self.last:
            raise PermissionError("Redis 授权无效")
        if not self.activated:
            w.write(cmd("SET", self.session, self.token, "PX", "86400000"))
            if await reader.readline() != b"+OK\r\n":
                raise ConnectionError
            self.activated = True
            w.write(cmd("SET", self.owner, self.session, "PX", "86400000"))
            if await reader.readline() != b"+OK\r\n":
                raise ConnectionError
        w.write(
            cmd("GET", self.session) + cmd("GET", self.owner) + cmd("SCRIPT", "LOAD", DEVICE_GATE)
        )
        if await read_bulk(reader) != self.token.encode():
            raise PermissionError("写入会话失效")
        if await read_bulk(reader) != self.session.encode():
            raise PermissionError("写入权已转移")
        self.sha = await read_bulk(reader) or b""
        if len(self.sha) != 40:
            raise ConnectionError

    async def _probe(self, link: Link, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        """同一字节流上验证会话、脚本及每个设备键的写权限，不续期也不补发。"""
        serial = link.submitted
        w.write(
            cmd(
                "EVALSHA",
                self.sha,
                "2",
                self.session,
                self.owner,
                self.token,
                str(self.first),
                str(self.last),
                "",
                *link.keys,
            )
        )
        async with asyncio.timeout(self.timeout):
            line = await r.readline()
        if line.startswith(b"-NOSCRIPT"):
            self._count("noscript")
            raise ConnectionError
        if line.startswith(
            (
                b"-STALE_",
                b"-GRANT_",
                b"-WRITE_REVOKED",
                b"-NOPERM",
                b"-ERR STALE_",
                b"-ERR GRANT_",
                b"-ERR WRITE_REVOKED",
            )
        ):
            raise PermissionError
        if line != b"+READY\r\n":
            raise ConnectionError("Redis 写探测失败")
        link.checked = serial
        link.barrier.set()
        self._count("probes")

    async def _receive(self, link: Link, r: asyncio.StreamReader) -> None:
        loop = asyncio.get_running_loop()
        due = loop.time() + 0.4 * (link.index + 1) / len(self.links)
        while not self.revoked:
            if not link.pending:
                link.wake.clear()
                if link.checked >= link.requested and loop.time() < due:
                    try:
                        async with asyncio.timeout_at(due):
                            await link.wake.wait()
                    except TimeoutError:
                        pass
                if not link.pending:
                    if link.writer is None or link.writer.is_closing():
                        raise ConnectionError
                    await self._probe(link, r, link.writer)
                    due = loop.time() + 0.4
                    continue
            n, slot, value, stamp, merged = link.pending[0]
            raw = None
            async with asyncio.timeout(self.timeout):
                head = await r.readline()
                if head.startswith((b"-STALE_", b"-GRANT_", b"-ERR STALE_", b"-ERR GRANT_")):
                    raise PermissionError
                if head.startswith(b"-NOSCRIPT"):
                    self._count("noscript")
                    raise ConnectionError
                if head.startswith(b"-"):
                    self._count("write_errors")
                elif head == b"*1\r\n":
                    row = await r.readline()
                    if row.startswith(b"$"):
                        size = int(row[1:])
                        if not HEADER_SIZE < size <= 1048576:
                            raise ConnectionError
                        raw = await r.readexactly(size)
                        if await r.readexactly(2) != b"\r\n":
                            raise ConnectionError
                    elif row in (b":1\r\n", b":2\r\n", b":0\r\n", b":-1\r\n"):
                        self._count(
                            {1: "confirmed", 2: "duplicate", 0: "rejected", -1: "conflict"}[
                                int(row[1:])
                            ]
                        )
                    else:
                        raise ConnectionError
                else:
                    raise ConnectionError
            link.pending.popleft()
            self.inflight -= 1
            link.used -= n
            self.used -= n
            if raw and not merged and slot.stamp == stamp:
                result, code = merge(slot.layout.frame(raw), value, time.time_ns() // 1000000)
                if code == 1:
                    self._submit(link, slot, result, stamp, raw)
                else:
                    self._count("rejected")
            elif raw:
                self._count("conflict")
            if not self.inflight:
                self.idle.set()

    async def _link(self, link: Link) -> None:
        if link.index:
            await self.initialized.wait()
        delay = 0.05
        while not self.revoked:
            w = None
            try:
                async with asyncio.timeout(self.timeout):
                    r, w = await asyncio.open_connection(self.host, self.port)
                    await self._open(r, w)
                    await self._probe(link, r, w)
                self.initialized.set()
                link.writer = w
                self.live += 1
                self.connected = self.live == len(self.links)
                delay = 0.05
                await self._receive(link, r)
            except PermissionError:
                self.revoked = True
                self._count("revoked")
                self.stop.set()
            except (OSError, ValueError, asyncio.IncompleteReadError):
                self._count("connection_errors")
            finally:
                if link.writer is not None:
                    link.writer = None
                    self.live -= 1
                self.connected = False
                link.barrier.set()
                if w:
                    w.transport.abort()
                if link.pending:
                    self._count("unknown", len(link.pending))
                self.inflight -= len(link.pending)
                self.used -= link.used
                link.used = 0
                link.pending.clear()
                if not self.inflight:
                    self.idle.set()
            if not self.revoked:
                await asyncio.sleep(delay * (1 + (link.index % 31) / 31))
                delay = min(delay * 2, 2.0)

    async def run(self) -> None:
        try:
            async with asyncio.TaskGroup() as group:
                self.group = group
                self.workers = {
                    link.index: group.create_task(self._link(link)) for link in self.links
                }
                await self.stop.wait()
                for task in self.workers.values():
                    task.cancel()
        finally:
            self.group = None
            self.workers.clear()


def _grant(
    response: pb.ServiceRuntimeConfigResponse, target: str, ids: set[str], db: int, prefix: str
) -> tuple[int, int, str]:
    policies = {p.id: p for p in response.policies}
    grants = set()
    found = set()
    now = time.time_ns() // 1000000
    for p in policies.values():
        if (
            not p.HasField("binding_spec")
            or not p.enabled
            or p.binding_spec.access != "write"
            or p.binding_spec.consumer != response.service_id
        ):
            continue
        resource = policies.get(p.binding_spec.resource_id)
        if (
            p.kind != "binding"
            or p.binding_spec.purpose != "realtime"
            or resource is None
            or resource.kind != "resource"
            or not resource.HasField("resource_spec")
        ):
            raise ValueError("Redis 写资源不存在")
        spec = resource.resource_spec
        if spec.kind != "redis" or spec.sink_id != target:
            continue
        first = max(p.from_ms, resource.from_ms)
        last = min(a.to_ms if a.HasField("to_ms") else 2**63 for a in (resource, p))
        if not (p.enabled and resource.enabled and first <= now < last):
            continue
        if (
            spec.redis_task_id not in ids
            or spec.redis_task_id in found
            or not spec.HasField("db_index")
            or spec.db_index != db
            or spec.key_prefix != prefix
            or p.farm_id != response.collector.farm.farm_id
            or resource.farm_id != p.farm_id
        ):
            raise ValueError("Redis 写授权不一致")
        grants.add((first, last, p.binding_spec.credential_ref))
        found.add(spec.redis_task_id)
    if len(policies) != len(response.policies):
        raise ValueError("重复 Redis 授权身份")
    if len(grants) != 1 or found != ids:
        raise ValueError("Redis 授权不完整")
    return grants.pop()
