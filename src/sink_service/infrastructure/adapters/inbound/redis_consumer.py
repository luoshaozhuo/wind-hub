"""独立 Modbus 出口使用采集快照，按原采样时标执行出口策略。"""

import asyncio
from datetime import UTC, datetime

from contracts import configuration_pb2 as pb
from contracts.redis_frame import reference
from contracts.scalar_codec import decode_scalar
from core.configuration.redis_layout import ReadLayouts, definition
from core.infrastructure.redis_reader import RedisReader
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import RealtimeEngine


class RedisIngress:
    def __init__(self, dto: pb.SinkRuntimeConfig):
        self.dto = dto
        self.tasks: dict[str, asyncio.Task[None]] = {}
        self.errors: dict[str, str] = {}

    @property
    def connected(self) -> bool:
        return (
            bool(self.tasks) and not self.errors and all(not t.done() for t in self.tasks.values())
        )

    @property
    def last_error(self) -> str:
        return next(iter(self.errors.values()), "")

    async def add(self, name: str, engine: RealtimeEngine) -> None:
        if name in self.tasks:
            raise ValueError("重复的 Modbus 采集源")
        dto = self.dto
        task = next(d for d in dto.deliveries if d.id == name)
        ids = {
            d.sink_id
            for d in dto.deliveries
            if d.effective_enabled and d.collector_task_id == task.collector_task_id
        }
        (target,) = [
            t for t in dto.targets if t.enabled and t.id in ids and t.target_type == "redis"
        ]
        params = {p.column: decode_scalar(p.value) for p in target.target_parameters}
        reader = RedisReader(
            f"{target.hostname or target.ip}:{target.port}",
            db_index=int(params["db_index"]),
            timeout_s=0.5,
        )
        tables = {t.table_name: t for t in dto.point_tables}
        types = {}
        definitions = []
        refs: list[str] = []
        for v in dto.devices:
            if not v.enabled or v.group != task.device_group or v.model_id != task.model_id:
                continue
            if v.farm_id != dto.farm.farm_id:
                raise ValueError("跨风场的 Modbus 来源")
            types[v.device_id] = v.device_type
            d = definition(
                task.collector_task_id,
                v.farm_id,
                task.collector_id,
                task.collector_task_id,
                v.device_id,
                tables[v.point_table_name],
                task.source_point_group,
                "all",
                "protocol",
            )
            definitions.append(d)
            refs.extend(
                reference(
                    ":".join((str(params["key_prefix"]), d.farm, d.collector, d.device, p)), d.task
                )
                for p in d.fields.names
                if engine.accepts(d.device, p)
            )
        keys = tuple(refs)
        reader.layouts = ReadLayouts(tuple(definitions))
        reader.layouts.bind(keys)
        await reader.ping()

        async def run() -> None:
            last: dict[int, tuple[str, str]] = {}
            try:
                while True:
                    try:
                        rows = await reader.read_points(keys)
                        now = datetime.now(UTC)
                        for i, row in enumerate(rows):
                            if row is None:
                                continue
                            identity = row["sample_id"], row.get("quality_sample_id", "")
                            if last.get(i) == identity:
                                continue
                            sample = DeliveryPoint(
                                row["wind_farm_id"],
                                row["collector_id"],
                                row["task_id"],
                                types[row["device_id"]],
                                row["device_id"],
                                row["point_table_id"],
                                row["batch_id"],
                                row["point_id"],
                                row["sample_id"],
                                row["value"],
                                row["quality"],
                                datetime.fromisoformat(row["sample_time"]),
                                datetime.fromisoformat(row["publish_time"]),
                                None,
                                500,
                            )
                            if engine.offer(sample, now=now):
                                last[i] = identity
                        self.errors.pop(name, None)
                    except (OSError, ValueError, asyncio.IncompleteReadError) as exc:
                        self.errors[name] = type(exc).__name__
                    await asyncio.sleep(0.02)
            finally:
                reader.close()

        self.tasks[name] = asyncio.create_task(run(), name=f"modbus:redis:{name}")

    async def remove(self, name: str) -> None:
        task = self.tasks.pop(name, None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.errors.pop(name, None)
