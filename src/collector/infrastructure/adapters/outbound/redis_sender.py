"""正常帧同步提交到非阻塞连接，常驻协程处理背压、异常质量及会话探测。"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from typing import Any, cast
from uuid import uuid4

from collector.application.batch_builder import PackedFrame
from collector.application.telemetry import CollectorTelemetry
from contracts import configuration_pb2 as pb
from contracts.acquisition_frame import decode_columns
from contracts.ordered_values import micros
from contracts.redis_frame import HEADER_SIZE, Block, Cell, Frame, Layout, device_key
from contracts.scalar_codec import decode_scalar
from core.configuration.projection import bind_projection
from core.configuration.redis_layout import definition
from core.domain import DataType
from core.domain.business_projection import HistoricalPointTable
from core.infrastructure.redis_wire import _GATE, _read, merge
from core.infrastructure.redis_wire import _redis_command as cmd
from core.infrastructure.secrets import resolve_secret

from .dispatch import Limits


@dataclass(slots=True)
class Slot:
    layout: Layout
    key: str
    table: HistoricalPointTable | None
    multiple: int
    interval: int
    direct: tuple[type[float] | type[bool] | None, ...] = ()
    latest: PackedFrame | None = None
    stamp: int = 0
    previous: bytes | None = None

    def __post_init__(self) -> None:
        """仅对等比例、同单位且类型完全一致的列省略逐点业务转换。"""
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

    def project(self, b: PackedFrame) -> Frame:
        d = self.layout.d
        if (
            b.published_us > 0
            and b.route == self.layout.route
            and b.layout.point_table_id == d.table
            and b.layout.names == d.fields.names
            and d.level == "protocol"
            and b.layout.farm == d.farm
            and b.layout.collector == d.collector
            and d.types == "d" * len(b.layout.names)
        ):
            stamp = micros(b.sample_time)
            return Frame(
                d.task,
                d.farm,
                d.collector,
                d.task,
                d.device,
                d.table,
                d.level,
                (),
                Block(
                    self.layout.schema,
                    self.layout.values.unpack_from(b.payload, -self.layout.values.size),
                    stamp,
                    b.published_us,
                    stamp // 1000 + 500,
                    (stamp,) * len(b.layout.names),
                ),
            )
        x = decode_columns(
            b.route,
            b.payload,
            b.layout,
            mode="realtime",
            max_samples=len(b.layout.names),
            max_bytes=len(b.payload),
        )
        at = micros(x.sample_time)
        pub = micros(x.publish_time)
        expiry = at // 1000 + 500
        c = d.fields
        if (
            x.point_table_id != d.table
            or x.device_id != d.device
            or x.task_id != d.task
            or x.collector_id != d.collector
            or x.wind_farm_id != d.farm
        ):
            raise ValueError("设备帧来源不符")
        values = []
        sources = []
        quality = []
        for j, (name, i) in enumerate(zip(c.names, c.indexes, strict=True)):
            if b.layout.names[i] != name:
                raise ValueError("测点顺序不符")
            v = x.values[i]
            if self.table and v is not None and type(v) is not self.direct[j]:
                v = self.table.project(name, v).value
            elif d.level == "raw":
                v = x.raw[i]
            values.append(v)
            sources.append(micros(t) if (t := x.source[i]) else None)
            q = x.qualities[i]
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


type Entry = tuple[int, PackedFrame, Frame]
type Window = tuple[int, int, list[Entry]]
_SKIP = cmd("CLIENT", "REPLY", "SKIP")


class RedisSender:
    """冻结代内的单目标写入者。就绪位图的交换与更新均不跨 await。"""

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
        self.ready = 0
        self.event = asyncio.Event()
        self.idle = asyncio.Event()
        self.idle.set()
        self.pending: asyncio.Queue[Window] = asyncio.Queue(limits.redis_inflight_requests)
        self.used = 0
        self.inflight = 0
        self.credit = asyncio.Event()
        self.credit.set()
        self.failed = False
        self.connected = False
        self.writer: asyncio.StreamWriter | None = None
        self.unprobed = 0
        self.unprobed_bytes = 0

    def _count(self, key: str, n: int = 1) -> None:
        self.counts[key] = self.counts.get(key, 0) + n
        self.telemetry.increment("collector.redis." + key, n)

    def _direct(self, slot: Slot, b: PackedFrame, stamp: int) -> bool:
        """仅提交全好帧，不等待网络。会话探测负责释放传输预算，不确认单帧。"""
        w = self.writer
        if (
            w is None
            or self.failed
            or self.inflight >= self.limits.redis_inflight_requests
            or w.is_closing()
        ):
            return False
        expiry = stamp // 1000 + 500
        if expiry <= time.time_ns() // 1000000:
            self._count("expired")
            return True
        try:
            frame = slot.project(b)
            if frame.block is None or not slot.layout.fixed:
                return False
            data = slot.layout.encode(frame)
            packet = _SKIP + cmd(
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
                b"",
                str(expiry),
            )
            size = len(packet)
            if self.used + size > self.limits.redis_inflight_bytes:
                return False
            w.write(packet)
        except (ValueError, TypeError, KeyError, IndexError, OverflowError):
            self._count("invalid")
            return True
        except (OSError, RuntimeError):
            self.failed = True
            self.event.set()
            return False
        self.unprobed += 1
        self.unprobed_bytes += size
        self.inflight += 1
        self.used += size
        self._count("submitted")
        self._count("unacknowledged")
        self.idle.clear()
        self.event.set()
        return True

    def offer(self, b: PackedFrame) -> None:
        if self.revoked:
            self._count("blocked")
            return
        for i in self.routes.get((b.task_id, b.device_id), []):
            slot = self.slots[i]
            stamp = micros(b.sample_time)
            if stamp < slot.stamp:
                self._count("out_of_order")
                continue
            if slot.multiple > 1 and stamp // (slot.interval * 1000) % slot.multiple:
                continue
            if slot.latest:
                self._count("overwritten")
            slot.stamp = stamp
            if self._direct(slot, b, stamp):
                slot.latest = None
                slot.previous = None
                self.ready &= ~(1 << i)
                return
            slot.latest = b
            slot.previous = None
            self.ready |= 1 << i
            self.idle.clear()
            self.event.set()

    async def drain(self) -> None:
        await self.idle.wait()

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
        w.write(cmd("GET", self.session) + cmd("GET", self.owner) + cmd("SCRIPT", "LOAD", _GATE))
        if await _read(reader) != self.token.encode():
            raise PermissionError("写入会话失效")
        if await _read(reader) != self.session.encode():
            raise PermissionError("写入权已转移")
        self.sha = await _read(reader) or b""
        if len(self.sha) != 40:
            raise ConnectionError

    def _window(self) -> tuple[bytes, list[Entry]]:
        """取当前就绪设备，按脚本上限分组；异常质量用原帧头做比较交换。"""
        args: list[bytes | str] = []
        keys = []
        items: list[Entry] = []
        now = time.time_ns() // 1000000
        work = 0
        while self.ready and work < 16:
            work += 1
            bit = self.ready & -self.ready
            self.ready ^= bit
            i = bit.bit_length() - 1
            slot = self.slots[i]
            b, slot.latest = slot.latest, None
            assert b is not None
            expiry = slot.stamp // 1000 + 500
            if expiry <= now:
                self._count("expired")
                continue
            try:
                value = slot.project(b)
                raw, slot.previous = slot.previous, None
                if raw:
                    value, code = merge(slot.layout.frame(raw), value, now)
                    if code != 1:
                        self._count("rejected")
                        continue
                data = slot.layout.encode(value)
            except (ValueError, TypeError, KeyError, IndexError, OverflowError):
                self._count("invalid")
                continue
            keys.append(slot.key)
            args.extend((data, raw[:HEADER_SIZE] if raw else b"", str(expiry)))
            items.append((i, b, value))
        return cmd(
            "EVALSHA",
            self.sha,
            str(len(keys) + 2),
            self.session,
            self.owner,
            *keys,
            self.token,
            str(self.first),
            str(self.last),
            "",
            *args,
        ), items

    async def _send(self, w: asyncio.StreamWriter) -> None:
        while not self.failed:
            if self.unprobed:
                # 同一连接上的空窗口只核验脚本、写权和授权时效。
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
                    )
                )
                self.pending.put_nowait((self.unprobed_bytes, self.unprobed, []))
                self.unprobed = self.unprobed_bytes = 0
                async with asyncio.timeout(self.timeout):
                    await w.drain()
                continue
            if not self.ready:
                self.event.clear()
                if not self.inflight:
                    self.idle.set()
                await self.event.wait()
                continue
            if self.inflight >= self.limits.redis_inflight_requests:
                self.credit.clear()
                await self.credit.wait()
                continue
            packet, items = self._window()
            if not items:
                if self.ready:
                    await asyncio.sleep(0)
                continue
            n = len(packet)
            if n > self.limits.redis_inflight_bytes:
                self._count("oversize", len(items))
                continue
            if n + self.used > self.limits.redis_inflight_bytes:
                for i, b, _ in items:
                    self.slots[i].latest = b
                    self.ready |= 1 << i
                self.credit.clear()
                await self.credit.wait()
                continue
            self.used += n
            self.inflight += 1
            self.pending.put_nowait((n, 1, items))
            w.write(packet)
            self._count("submitted", len(items))
            async with asyncio.timeout(self.timeout):
                await w.drain()
            if self.ready:
                await asyncio.sleep(0)

    async def _receive(self, r: asyncio.StreamReader) -> None:
        try:
            while True:
                n, count, items = await self.pending.get()
                self.pending.task_done()
                async with asyncio.timeout(self.timeout):
                    head = await r.readline()
                    if head.startswith((b"-STALE_", b"-GRANT_")):
                        raise PermissionError
                    if head.startswith(b"-NOSCRIPT"):
                        self._count("noscript")
                        raise ConnectionError
                    if head != f"*{len(items)}\r\n".encode():
                        raise ConnectionError
                    for i, b, _ in items:
                        row = await r.readline()
                        if row.startswith(b"$"):
                            size = int(row[1:])
                            if not HEADER_SIZE < size <= 1048576:
                                raise ConnectionError
                            raw = await r.readexactly(size + 2)
                            if raw[-2:] != b"\r\n":
                                raise ConnectionError
                            slot = self.slots[i]
                            if slot.latest is None and slot.stamp == micros(b.sample_time):
                                slot.previous = raw[:-2]
                                slot.latest = b
                                self.ready |= 1 << i
                                self.event.set()
                        elif row in (b":1\r\n", b":2\r\n", b":0\r\n", b":-1\r\n"):
                            self._count(
                                {
                                    b"1": "confirmed",
                                    b"2": "duplicate",
                                    b"0": "rejected",
                                    b"-": "conflict",
                                }[row[1:2]]
                            )
                        else:
                            raise ConnectionError
                self.used -= n
                self.inflight -= count
                self.credit.set()
                if not self.ready and not self.inflight:
                    self.idle.set()
        except PermissionError:
            self.revoked = True
        finally:
            self.failed = True
            self.credit.set()
            self.event.set()

    async def run(self) -> None:
        while not self.revoked:
            w = None
            receiver = None
            try:
                async with asyncio.timeout(self.timeout):
                    r, w = await asyncio.open_connection(self.host, self.port)
                    await self._open(r, w)
                self.failed = False
                self.connected = True
                self.writer = w
                receiver = asyncio.create_task(self._receive(r))
                await self._send(w)
            except PermissionError:
                self.revoked = True
            except (OSError, ValueError, asyncio.IncompleteReadError):
                self._count("connection_errors")
            finally:
                self.writer = None
                self.unprobed = self.unprobed_bytes = 0
                self.connected = False
                if w:
                    w.transport.abort()
                if receiver:
                    receiver.cancel()
                    await asyncio.gather(receiver, return_exceptions=True)
                if self.inflight:
                    self._count("unknown_windows", self.inflight)
                self.used = self.inflight = 0
                while not self.pending.empty():
                    self.pending.get_nowait()
                    self.pending.task_done()
                self.credit.set()
                if not self.ready:
                    self.idle.set()
            if not self.revoked:
                # 断线时也回收过期槽位，避免停机为已经过期的实时帧等待。
                now = time.time_ns() // 1000000
                for i, slot in enumerate(self.slots):
                    if slot.latest and slot.stamp // 1000 + 500 <= now:
                        slot.latest = None
                        slot.previous = None
                        self.ready &= ~(1 << i)
                        self._count("expired")
                if not self.ready:
                    self.idle.set()
                await asyncio.sleep(0.05)
        self._count("revoked")
        self.idle.set()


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
            or p.binding_spec.access != "write"
            or p.binding_spec.consumer != response.service_id
        ):
            continue
        resource = policies[p.binding_spec.resource_id]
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
    if not policies:
        return 0, 2**63, ""
    if len(grants) != 1 or found != ids:
        raise ValueError("Redis 授权不完整")
    return grants.pop()
