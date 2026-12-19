"""EE 在线服务。配置切换与输入事务互斥，历史结果查询独立于消费健康。"""

import asyncio
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from contracts import common_pb2 as common
from contracts import configuration_pb2 as config
from contracts import energy_evaluator_config_pb2 as cfg
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.common_runtime import timestamp
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)
from energy_evaluator.infrastructure.adapters.inbound.business import resolve_sources
from energy_evaluator.infrastructure.adapters.inbound.kafka import Consumer
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger, encode
from energy_evaluator.infrastructure.ingestion import Feed, Ingestion, prepare, seal_task


@dataclass(frozen=True)
class Prepared:
    config: cfg.EnergyEvaluatorServiceConfig
    feeds: dict[tuple[str, str], Feed]
    config_hash: str

    def fixed(self) -> tuple[object, ...]:
        c = self.config
        return (
            c.service_id,
            c.farm_id,
            c.bind_host,
            c.port,
            c.options.queue_limit,
            c.options.result_path,
            c.options.storage_id,
            c.options.energy_manager_id,
            tuple(
                sorted((t.options.target_scope, v) for t in c.tasks for v in t.options.target_ids)
            ),
            tuple(sorted(b.options.source_ref for b in c.bases)),
            tuple(sorted(encode(d) for d in c.sources)),
            tuple(sorted((t.id, t.kafka_delivery_id) for t in c.tasks)),
        )


async def load(
    boot: RuntimeBootstrap, source: CurrentRuntimeConfig, domain: str, sinks: tuple[str, ...]
) -> Prepared:
    c = source.config.energy_evaluator
    if any(d.credential_ref for d in c.sources):
        raise ValueError("Kafka 凭据引用尚未解析，拒绝匿名降级")
    sources = await resolve_sources(boot, source, sinks)
    return Prepared(c, prepare(c, sources, domain), source.config_hash)


class Service:
    """持有一个结果库和本进程的订阅生命周期。"""

    def __init__(
        self,
        boot: RuntimeBootstrap,
        source: CurrentRuntimeConfig,
        first: Prepared,
        ledger: Ledger,
        domain: str,
        sinks: tuple[str, ...],
    ) -> None:
        self.tasks = Tasks(ledger, first.config, seal_task)
        self.events: deque[common.Event] = deque(maxlen=1024)
        self.gate = asyncio.Lock()
        self.consumers: dict[tuple[str, str], Consumer] = {}
        self.workers: list[asyncio.Task[None]] = []
        self.stopping = False
        self.failed = False
        self.ingestion = Ingestion(self.tasks, first.config_hash)
        for key, feed in first.feeds.items():
            servers = {
                tuple(s.bootstrap_servers)
                for s in first.config.sources
                if (s.cluster_ref, s.topic) == key
            }
            if len(servers) != 1 or not next(iter(servers)):
                raise ValueError("Kafka 来源端点缺失或冲突")
            self.consumers[key] = Consumer(
                feed, servers.pop(), first.config.options.queue_limit, self.ingestion, self.gate
            )

        async def fetch() -> CurrentRuntimeConfig:
            return await get_runtime_config(boot, config.SERVICE_ENERGY_EVALUATOR)

        async def stage(candidate: CurrentRuntimeConfig) -> Prepared:
            raw = candidate.config.energy_evaluator
            if Prepared(raw, {}, candidate.config_hash).fixed() != first.fixed():
                raise RestartRequiredError("需要重启以替换监听、来源或结果库")
            new = await load(boot, candidate, domain, sinks)
            if new.feeds.keys() - self.consumers.keys():
                raise RestartRequiredError("新增 Kafka 订阅需要重启")
            return new

        async def activate(new: Prepared) -> None:
            async with self.gate:
                old = self.manager.current.resource
                affected = set()
                for key, previous in old.feeds.items():
                    replacement = new.feeds.get(key)
                    for identity, plan in previous.plans.items():
                        if (
                            replacement is None
                            or identity not in replacement.plans
                            or plan.snapshot != replacement.plans[identity].snapshot
                            or previous.devices != replacement.devices
                        ):
                            affected.add(identity[0])
                await asyncio.to_thread(self.tasks.reload, new.config, affected)
                for key, consumer in self.consumers.items():
                    if key in new.feeds:
                        consumer.feed = new.feeds[key]
                    else:
                        previous = consumer.feed
                        consumer.feed = Feed(previous.source, previous.topic, previous.devices, {})
                self.ingestion.config_hash = new.config_hash
                self.record("CONFIG_APPLIED")

        async def release(_: Prepared) -> None:
            # Prepared 只有不可变描述，不持有连接。
            return None

        self.manager: RuntimeReloadManager[Prepared] = RuntimeReloadManager(
            EffectiveConfiguration(source, first, datetime.now(UTC)),
            fetch=fetch,
            prepare=stage,
            activate=activate,
            discard=release,
            close_old=release,
        )

    def record(self, code: str) -> None:
        self.events.append(
            common.Event(
                event_id=uuid4().hex,
                timestamp=timestamp(datetime.now(UTC)),
                severity="ERROR" if code == "INPUT_FAILED" else "INFO",
                source="energy_evaluator",
                error_code=code,
                message=code,
            )
        )

    @property
    def state(self) -> common.RuntimeState.ValueType:
        if self.stopping:
            return common.RUNTIME_STOPPING
        if not self.tasks.config.enabled:
            return common.RUNTIME_DISABLED
        if self.failed:
            return common.RUNTIME_DEGRADED
        if self.tasks.ready:
            return common.RUNTIME_READY
        return common.RUNTIME_STARTING

    async def _observe(self, consumer: Consumer) -> None:
        try:
            await consumer.run()
        except Exception as exc:
            consumer.failed = exc
            self.failed = True
            self.tasks.ready = False
            self.record("INPUT_FAILED")
            with self.tasks.ledger.lock:
                for task, _ in consumer.feed.plans:
                    state = self.tasks.states[task]
                    if state.requested:
                        state.state = "FAULTED"
                        state.reason = "INPUT_FAILED"
                        state.missing_dependencies.append("business")

    async def monitor(self) -> None:
        self.record("START")
        self.workers = [asyncio.create_task(self._observe(c)) for c in self.consumers.values()]
        try:
            while not self.stopping:
                self.tasks.ready = not self.failed and all(
                    c.active and not c.failed for c in self.consumers.values()
                )
                await asyncio.sleep(0.2)
        finally:
            self.tasks.ready = False
            for consumer in self.consumers.values():
                consumer.stopping = True
            await asyncio.gather(*self.workers)
