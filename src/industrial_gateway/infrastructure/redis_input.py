"""由采集任务的授权映射驱动 G1，不重置采集时间或续期。"""

from __future__ import annotations

import asyncio
import contextlib
import json
import math
from datetime import UTC, datetime, timedelta
from time import monotonic

from contracts import configuration_pb2 as pb
from contracts.ordered_values import instant
from contracts.redis_frame import PointView, reference
from contracts.scalar_codec import decode_scalar
from core.configuration.redis_layout import ReadLayouts
from core.domain.target_conversion import target_value
from core.infrastructure import simulation_frame
from core.infrastructure.redis_reader import RedisReader
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer


async def _next_slot(planned: float, period: float) -> float:
    """只等待原基准的下一个有效槽，超期不连续追读。"""
    loop = asyncio.get_running_loop()
    now = loop.time()
    planned += max(1, math.floor((now - planned) / period)) * period
    await asyncio.sleep(max(0.0, planned - now))
    return planned


class GatewayInput:
    """启动时冻结变量归属、转换和读取计划，断线时按源截止时间失效。"""

    def __init__(self, runtime: GatewayApplicationRuntime, source: pb.GatewayInput, revision: str):
        d = source.mapping
        target = source.redis
        params = {v.column: decode_scalar(v.value) for v in target.target_parameters}
        prefix = str(params["key_prefix"])
        if not target.enabled or target.target_type != "redis" or not prefix or d.interval_ms <= 0:
            raise ValueError("无效的 Gateway 实时来源")
        self.reader = RedisReader(
            f"{target.hostname or target.ip}:{target.port}",
            db_index=int(params["db_index"]),
            timeout_s=0.5,
        )
        self.reader.layouts = ReadLayouts.from_frozen((d,), revision)
        self.server = source.server_id
        self.runtime = runtime
        instance = runtime.instances[self.server]
        self.store = instance.store
        owned = runtime.redis_targets.get(self.server, frozenset())
        bound: set[str] = set()
        indexes: dict[str, int] = {}
        self.targets: list[tuple[int, str, str, str]] = []
        units = {
            p.point_name: (p.raw_unit if d.data_level == "protocol" else p.business_unit)
            for p in d.point_table.points
        }
        self.failure = ""
        for row in json.loads(source.target_mappings):
            name = row["variable_id"]
            op = row.get("conversion", "")
            if row["source_point_id"] not in units:
                raise ValueError("未授权的 G1 来源列")
            if name in owned or name in bound or name not in instance.config.variables:
                raise ValueError("未授权或重复的 G1 目标变量")
            if op not in ("", "int01_to_bool", "w_to_kw", "var_to_kvar", "rad_s_to_rpm"):
                raise ValueError("不支持的 G1 单位转换")
            key = reference(
                ":".join(
                    (
                        prefix,
                        d.farm_id,
                        d.collector_id,
                        row["source_device_id"],
                        row["source_point_id"],
                    )
                ),
                d.delivery_id,
            )
            self.targets.append(
                (indexes.setdefault(key, len(indexes)), name, op, units[row["source_point_id"]])
            )
            bound.add(name)
        self.keys = tuple(indexes)
        self.reader.layouts.bind(self.keys)
        runtime.redis_targets[self.server] = owned | bound
        listener = instance.protocol_server
        if isinstance(listener, DeviceModbusServer):
            listener.required_sources = runtime.redis_targets[self.server]
            listener.on_rejection = self._rejected
        self._delivery = d.delivery_id
        self.period = 0.1
        self.store.source_deadlines[self._delivery] = datetime.min.replace(tzinfo=UTC)

    def _rejected(self, message: str) -> None:
        self.runtime.observability.event(
            self.server, message, severity="WARNING", error_code="WRITE_REJECTED"
        )

    async def poll(self) -> None:
        started = monotonic()
        rows = await self.reader.read_points(self.keys)
        now = datetime.now(UTC)
        updated = 0
        invalid = False
        incomplete = False
        previous = -1
        expiry = now
        for i, name, op, unit in self.targets:
            row = rows[i]
            if row is None or row["quality"] != "good" or row["value"] is None:
                self.store.invalidate(name, now)
                incomplete = True
                continue
            if isinstance(row, PointView):
                stamp = row.stamp
                if previous != row.expiry_ms:
                    expiry = instant(row.expiry_ms * 1000)
                    previous = row.expiry_ms
            else:
                stamp = datetime.fromisoformat(row["sample_time"])
                previous = -1
                expiry = stamp.replace(microsecond=stamp.microsecond // 1000 * 1000) + timedelta(
                    milliseconds=500
                )
            if not stamp <= now < expiry:
                self.store.invalidate(name, now)
                incomplete = True
                continue
            try:
                updated += self.store.accept_source(
                    name, target_value(row["value"], op, unit), stamp, expiry, now
                )
            except (ValueError, TypeError, OverflowError):
                self.store.invalidate(name, now)
                invalid = True
        self.store.source_deadlines[self._delivery] = max(
            (self.store.read(name).expires_at or now for _, name, _, _ in self.targets), default=now
        )
        if updated:
            self.runtime.observability.latency(self.server, (monotonic() - started) * 1000)
            self.runtime.observability.record(self.server, "update_batches_total")
            self.runtime.observability.record(self.server, "updated_variables_total", updated)
        self._report("redis_invalid" if invalid else "redis_incomplete" if incomplete else "")

    def _report(self, reason: str) -> None:
        if self.failure != reason:
            self.failure = reason
            self.runtime.observability.event(
                self.server,
                f"{reason or 'redis_recovered'} delivery={self._delivery}",
                severity="WARNING" if reason else "INFO",
            )

    async def run(self) -> None:
        start = asyncio.get_running_loop().time()
        try:
            while True:
                try:
                    await self.poll()
                except (OSError, ValueError, asyncio.IncompleteReadError):
                    self._report("redis_read_error")
                start = await _next_slot(start, self.period)
        finally:
            self.reader.close()


class SimulationInput:
    """按目标设备批读 DG 帧。单机坏帧不能中断其他机器。"""

    def __init__(self, runtime: GatewayApplicationRuntime, farm: str):
        self.reader = simulation_frame.connection(0.2)
        self.runtime = runtime
        self.servers = tuple(runtime.instances)
        self.keys = tuple(simulation_frame.key(farm, name) for name in self.servers)
        self.previous: dict[str, bytes] = {}
        self.last: dict[str, tuple[str, int, datetime]] = {}
        for instance in runtime.instances.values():
            instance.store.source_deadlines["dg"] = datetime.min.replace(tzinfo=UTC)

    def apply(self, name: str, data: bytes | None, now: datetime, started: float) -> None:
        store = self.runtime.instances[name].store
        if data is None:
            if name in self.previous:
                store.expire_columns(now)
            store.source_deadlines["dg"] = now
            self.previous.pop(name, None)
            return
        if self.previous.get(name) == data:
            return
        frame = simulation_frame.decode(data)
        stamp = instant(frame.stamp_us)
        expiry = stamp + timedelta(milliseconds=500)
        last = self.last.get(name)
        if (
            not frame.owner
            or not stamp <= now < expiry
            or (
                last
                and (stamp <= last[2] or (frame.owner == last[0] and frame.sequence <= last[1]))
            )
        ):
            raise ValueError("invalid DG watermark")
        if last and frame.owner != last[0]:
            store.expire_columns(now)
        updated = store.accept_columns(frame.names, frame.values, stamp, expiry, now)
        if not updated:
            raise ValueError("no valid DG point")
        self.previous[name] = data
        self.last[name] = (frame.owner, frame.sequence, stamp)
        store.source_deadlines["dg"] = expiry
        self.runtime.observability.latency(name, (monotonic() - started) * 1000)
        self.runtime.observability.record(name, "update_batches_total")
        self.runtime.observability.record(name, "updated_variables_total", updated)

    async def poll(self) -> None:
        if not self.keys:
            return
        started = monotonic()
        rows = await self.reader.mget(self.keys)
        # 整个设备在同一轮内安装，设备间为协议收发和失效检查让出执行权。
        release_at = monotonic() + 0.002
        for index, (name, data) in enumerate(zip(self.servers, rows, strict=True)):
            if index and index % 8 == 0 and monotonic() >= release_at:
                await asyncio.sleep(0)
                release_at = monotonic() + 0.002
            try:
                self.apply(name, data, datetime.now(UTC), started)
            except (KeyError, ValueError, TypeError, OverflowError, OSError):
                self.runtime.instances[name].store.expire_columns(datetime.now(UTC))
                self.runtime.instances[name].store.source_deadlines["dg"] = datetime.now(UTC)
                self.previous.pop(name, None)

    async def run(self) -> None:
        start = asyncio.get_running_loop().time()
        try:
            while True:
                with contextlib.suppress(OSError, ValueError, EOFError):
                    await self.poll()
                start = await _next_slot(start, 0.1)
        finally:
            self.reader.close()
