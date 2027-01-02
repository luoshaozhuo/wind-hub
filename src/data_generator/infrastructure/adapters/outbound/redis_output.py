"""按设备原子发布最新快照。旧任务不能续期或释放其他代的写权。"""

import asyncio
import time
from collections import defaultdict, deque
from uuid import uuid4

import msgspec

from core.infrastructure.simulation_frame import Frame, connection, key
from data_generator.domain.model import (
    DataBatch,
    DeliveryResult,
    DeviceFrame,
    GeneratorError,
    OutputTarget,
    Scalar,
)
from data_generator.domain.scenario import Scenario

_CLAIM = """
for _,k in ipairs(KEYS) do
 if redis.call('exists',k..':owner')==1 then return 0 end
end
for _,k in ipairs(KEYS) do
 redis.call('del', k)
 redis.call('hset', k..':owner','id',ARGV[1],'seq',-1,'stamp',0)
 redis.call('expire',k..':owner',30)
end
return 1
"""
_RENEW = """
for _,k in ipairs(KEYS) do
 local id=redis.call('hget',k..':owner','id')
 if id and id~=ARGV[1] then return 0 end
end
for _,k in ipairs(KEYS) do
 local o=k..':owner'
 if redis.call('exists',o)==0 then
  redis.call('del',k)
  redis.call('hset',o,'id',ARGV[1],'seq',-1,'stamp',0)
 end
 redis.call('expire',o,30)
end
return 1
"""
_RELEASE = """
for _,k in ipairs(KEYS) do
 if redis.call('hget',k..':owner','id')==ARGV[1] then redis.call('del',k,k..':owner') end
end
return 1
"""
_WRITE = """
local k=KEYS[1]
local o=k..':owner'
local old=redis.call('hmget',o,'id','seq','stamp')
if not old[1] then return -2 end
if old[1]~=ARGV[1] then return -1 end
local t=redis.call('time')
local now=t[1]*1000000+t[2]
local stamp=tonumber(ARGV[3])
if stamp>now or stamp+500000<=now
 or stamp<=tonumber(old[3]) or tonumber(ARGV[2])<=tonumber(old[2]) then return 0 end
redis.call('set',k,ARGV[4],'PXAT',math.floor(stamp/1000)+500)
redis.call('hset',o,'seq',ARGV[2],'stamp',ARGV[3])
redis.call('expire',o,30)
return 1
"""


class RedisWriter:
    """有界连接池。只有 Redis 确认更新才统计成功。"""

    def __init__(self, *, farm: str, timeout: float, max_points: int, max_inflight: int):
        if min(max_points, max_inflight, timeout) <= 0:
            raise GeneratorError("invalid Redis output bounds")
        self.farm = farm
        self.limit = max_points
        self.renewals: dict[str, asyncio.Task[None]] = {}
        self.control = connection(timeout)
        self.clients = [connection(timeout) for _ in range(max_inflight)]
        self.owners: dict[str, tuple[str, dict[str, str]]] = {}
        self.channels: dict[str, int] = {}
        self.active: dict[str, int] = defaultdict(int)
        self.write_durations: deque[tuple[float, str, float]] = deque(maxlen=10000)
        self.native_started: dict[str, int] = {}
        self.cache: dict[str, tuple[tuple[OutputTarget, ...], list[DeliveryResult]]] = {}

    @property
    def unsafe_gateways(self) -> frozenset[str]:
        return frozenset(k for _, keys in self.owners.values() for k in keys)

    @property
    def unsettled_gateways(self) -> frozenset[str]:
        return frozenset(k for k, n in self.active.items() if n)

    def has_claims(self, owner_id: str) -> bool:
        return owner_id in self.owners

    async def validate(self, scenario: Scenario) -> None:
        targets = {m.target for m in scenario.mappings}
        if (
            not targets
            or len(targets) != len(scenario.mappings)
            or any(t.gateway_id not in scenario.gateways for t in targets)
        ):
            raise GeneratorError("invalid Redis mapping")
        try:
            await self.control.ping()
        except (OSError, EOFError, ValueError) as exc:
            raise GeneratorError("Redis unavailable") from exc

    async def claim(self, scenario: Scenario, owner_id: str) -> None:
        if not owner_id or owner_id in self.owners:
            raise GeneratorError("invalid owner")
        keys = {m.target.gateway_id: key(self.farm, m.target.gateway_id) for m in scenario.mappings}
        token = uuid4().hex
        try:
            # 不让首轮计量承担连接创建和选库开销。按设备顺序均分连接。
            channels = {name: i % len(self.clients) for i, name in enumerate(keys)}
            async with asyncio.TaskGroup() as group:
                for i in set(channels.values()):
                    group.create_task(self.clients[i].eval_int("return 1", ()))
        except ExceptionGroup as exc:
            raise GeneratorError("Redis unavailable") from exc
        try:
            claimed = keys and await self.control.eval_int(_CLAIM, tuple(keys.values()), token)
        except (OSError, EOFError, ValueError) as exc:
            raise GeneratorError("Redis unavailable") from exc
        if not claimed:
            raise GeneratorError("target ownership conflict")
        self.channels.update(channels)
        self.owners[owner_id] = (token, keys)
        self.renewals[owner_id] = asyncio.create_task(self._maintain(token, tuple(keys.values())))

    async def _maintain(self, token: str, keys: tuple[str, ...]) -> None:
        """仅活跃代可恢复 Redis 重启丢失的所有权，旧数据请求不能创建写权。"""
        end = time.monotonic() + 29
        while True:
            await asyncio.sleep(0.5)
            if time.monotonic() >= end:
                return
            started = time.monotonic()
            try:
                async with asyncio.timeout_at(end):
                    if not await self.control.eval_int(_RENEW, keys, token):
                        return
            except (ValueError, OSError, EOFError):
                continue
            end = started + 29

    async def release(self, scenario: Scenario, owner_id: str) -> bool:
        if owner_id not in self.owners:
            return True
        token, keys = self.owners[owner_id]
        task = self.renewals.get(owner_id)
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        try:
            await self.clients[0].eval_int(_RELEASE, tuple(keys.values()), token)
        except (ValueError, OSError, EOFError):
            return False
        for name in keys:
            self.channels.pop(name, None)
            self.cache.pop(name, None)
            self.active.pop(name, None)
        self.renewals.pop(owner_id, None)
        self.owners.pop(owner_id, None)
        return True

    async def send(
        self, scenario: Scenario, batch: DataBatch | DeviceFrame
    ) -> list[DeliveryResult]:
        if (
            isinstance(batch, DeviceFrame)
            and scenario.direct_gateway
            and batch.names == scenario.direct_names
            and batch.device_id == scenario.mappings[0].device_id
        ):
            return await self._publish(
                batch,
                scenario.direct_gateway,
                scenario.direct_targets,
                scenario.direct_ids,
                batch.values,
            )
        points = {(p.device_id, p.point_id): p.value for p in batch.points}
        groups: dict[str, list[tuple[OutputTarget, Scalar]]] = defaultdict(list)
        for pair, target in scenario.output_routes:
            if pair in points:
                groups[target.gateway_id].append((target, points[pair]))
        replies = await asyncio.gather(
            *(
                self._publish(
                    batch,
                    g,
                    tuple(t for t, _ in rows),
                    tuple(t.variable_id for t, _ in rows),
                    tuple(v for _, v in rows),
                )
                for g, rows in groups.items()
            )
        )
        return [r for group in replies for r in group]

    async def _publish(
        self,
        batch: DataBatch | DeviceFrame,
        gateway: str,
        targets: tuple[OutputTarget, ...],
        names: tuple[str, ...],
        values: tuple[Scalar, ...],
    ) -> list[DeliveryResult]:
        owner = self.owners.get(batch.source_id)
        if not owner or gateway not in owner[1] or self.renewals[batch.source_id].done():
            return [DeliveryResult(t, "FAILED", "LEASE_NOT_HELD") for t in targets]
        if len(names) != len(values) or len(names) > self.limit:
            return [DeliveryResult(t, "FAILED", "INVALID_FRAME") for t in targets]
        start = time.monotonic()
        self.active[gateway] += 1
        try:
            frame = Frame(
                owner[0], batch.sequence, round(batch.produced_at.timestamp() * 1e6), names, values
            )
            client = self.clients[self.channels[gateway]]
            payload = msgspec.msgpack.encode(frame)
            if len(payload) > 1048576:
                return [DeliveryResult(t, "FAILED", "INVALID_FRAME") for t in targets]
            self.native_started[gateway] = self.native_started.get(gateway, 0) + 1
            result = await client.eval_int(
                _WRITE,
                (owner[1][gateway],),
                owner[0],
                str(batch.sequence),
                str(frame.stamp_us),
                payload,
            )
            if result == -2:
                return [DeliveryResult(t, "FAILED", "REDIS_RECOVERING") for t in targets]
            if result != 1:
                return [
                    DeliveryResult(t, "FAILED", "LEASE_LOST" if result == -1 else "STALE")
                    for t in targets
                ]
            cached = self.cache.get(gateway)
            if cached is None or cached[0] != targets:
                cached = (targets, [DeliveryResult(t, "SUCCESS") for t in targets])
                self.cache[gateway] = cached
            return cached[1]
        except (OSError, ValueError, EOFError):
            return [DeliveryResult(t, "UNKNOWN", "REDIS_UNCONFIRMED") for t in targets]
        finally:
            self.active[gateway] -= 1
            self.write_durations.append(
                (time.monotonic(), gateway, (time.monotonic() - start) * 1000)
            )

    async def wait_settled(self, gateway_ids: frozenset[str], timeout: float) -> bool:
        try:
            async with asyncio.timeout(timeout):
                while gateway_ids & self.unsettled_gateways:
                    await asyncio.sleep(0.005)
        except TimeoutError:
            return False
        return True

    async def drain(self) -> None:
        while self.unsettled_gateways:
            await asyncio.sleep(0.005)

    async def close(self) -> bool:
        await self.drain()
        for task in self.renewals.values():
            task.cancel()
        await asyncio.gather(*self.renewals.values(), return_exceptions=True)
        self.control.close()
        for client in self.clients:
            client.close()
        return not self.owners
