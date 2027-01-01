"""EE 在线服务。配置切换与输入事务互斥，历史结果查询独立于采样查询状态。"""

import asyncio
import logging
import time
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
from core.configuration.redis_layout import ReadLayouts
from core.infrastructure.common_runtime import timestamp
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)
from energy_evaluator.application.use_cases.lifecycle import activate_generation
from energy_evaluator.infrastructure.adapters.inbound.business import resolve_sources
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.history import History
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger, encode
from energy_evaluator.infrastructure.bindings import Feed, prepare
from energy_evaluator.infrastructure.storage_scan import Scanner


@dataclass(frozen=True)
class Prepared:
    config: cfg.EnergyEvaluatorServiceConfig
    feeds: dict[tuple[str, str], Feed]
    config_hash: str
    realtime: ReadLayouts | None = None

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
    sources = await resolve_sources(boot, source, sinks)
    return Prepared(
        c,
        prepare(c, sources, domain),
        source.config_hash,
        ReadLayouts.from_frozen(source.config.redis_layouts, source.config_hash),
    )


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
        self.tasks = Tasks(ledger, first.config)
        self.events: deque[common.Event] = deque(maxlen=1024)
        self.gate = asyncio.Lock()
        self.feeds = first.feeds
        self.failed = False
        self.stopping = False
        self.scanner: Scanner | None = None

        async def fetch() -> CurrentRuntimeConfig:
            return await get_runtime_config(boot, config.SERVICE_ENERGY_EVALUATOR)

        async def stage(candidate: CurrentRuntimeConfig) -> Prepared:
            raw = candidate.config.energy_evaluator
            if Prepared(raw, {}, candidate.config_hash).fixed() != first.fixed():
                raise RestartRequiredError("需要重启以替换监听、来源或结果库")
            new = await load(boot, candidate, domain, sinks)
            if new.feeds.keys() - self.feeds.keys():
                raise RestartRequiredError("新增测量绑定需要重启")
            return new

        async def activate(new: Prepared) -> None:
            async with self.gate:
                old = self.manager.current.resource

                def publish(feeds: dict[tuple[str, str], Feed]) -> None:
                    self.feeds = feeds
                    if self.scanner:
                        self.scanner.revision = new.config_hash

                await activate_generation(
                    old.feeds,
                    new.feeds,
                    lambda feed: (
                        feed.devices,
                        {key: value.snapshot for key, value in feed.plans.items()},
                    ),
                    lambda affected: asyncio.to_thread(self.tasks.reload, new.config, affected),
                    publish,
                )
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

    def attach_storage(self, history: History) -> None:
        self.scanner = Scanner(self.tasks, history, self.manager.current.resource.config_hash)

    async def monitor(self) -> None:
        scanner = self.scanner
        if scanner is None:
            raise RuntimeError("评价需要 Storage 只读连接")
        self.record("START")
        self.tasks.ready = True
        limit = asyncio.Semaphore(min(8, self.tasks.config.options.queue_limit))

        async def poll(feed: Feed, task: str, target: str, now: int) -> bool:
            binding = feed.plans[task, target]
            async with limit:
                jobs = await asyncio.to_thread(
                    scanner.schedule, binding, feed.devices[binding.plan.source_device], target, now
                )
                good = True
                for job in jobs:
                    if self.stopping:
                        break
                    ok = await asyncio.to_thread(scanner.run, job, now)
                    good = good and ok
                return good

        try:
            while not self.stopping:
                async with self.gate:
                    now = time.time_ns() // 1000
                    results = await asyncio.gather(
                        *(poll(f, t, o, now) for f in self.feeds.values() for t, o in f.plans),
                        return_exceptions=True,
                    )
                    for result in results:
                        if isinstance(result, Exception):
                            logging.getLogger(__name__).error(
                                "Storage 评价任务异常 %s", type(result).__name__
                            )
                    failed = any(result is not True for result in results)
                    if failed != self.failed:
                        self.record("INPUT_FAILED" if failed else "INPUT_RESTORED")
                    self.failed = failed
                await asyncio.sleep(1)
        finally:
            self.tasks.ready = False
