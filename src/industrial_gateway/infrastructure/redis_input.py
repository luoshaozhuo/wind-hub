"""由采集任务的授权映射驱动 G1，不重置采集时间或续期。"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta

from contracts import configuration_pb2 as pb
from contracts.ordered_values import instant
from contracts.redis_frame import PointView, reference
from contracts.scalar_codec import decode_scalar
from core.configuration.redis_layout import ReadLayouts
from core.domain.target_conversion import target_value
from core.infrastructure.redis_reader import RedisReader
from industrial_gateway.application.runtime import GatewayApplicationRuntime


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
        self.period = min(0.02, d.interval_ms / 5000)

    async def poll(self) -> None:
        rows = await self.reader.read_points(self.keys)
        now = datetime.now(UTC)
        updated = 0
        invalid = False
        previous = -1
        expiry = now
        for i, name, op, unit in self.targets:
            row = rows[i]
            if row is None or row["quality"] != "good" or row["value"] is None:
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
            try:
                updated += self.store.accept_source(
                    name, target_value(row["value"], op, unit), stamp, expiry, now
                )
            except (ValueError, TypeError, OverflowError):
                invalid = True
        if updated:
            self.runtime.observability.record(self.server, "update_batches_total")
            self.runtime.observability.record(self.server, "updated_variables_total", updated)
        self._report("redis_invalid" if invalid else "")

    def _report(self, reason: str) -> None:
        if self.failure != reason:
            self.failure = reason
            self.runtime.observability.event(
                self.server, reason or "redis_recovered", severity="WARNING" if reason else "INFO"
            )

    async def run(self) -> None:
        try:
            while True:
                try:
                    await self.poll()
                except (OSError, ValueError, asyncio.IncompleteReadError):
                    self._report("redis_read_error")
                await asyncio.sleep(self.period)
        finally:
            self.reader.close()
