"""EE 独立 Kafka 消费组。只提交已持久化的连续前缀。"""

from __future__ import annotations

import asyncio

from aiokafka import AIOKafkaConsumer, ConsumerRebalanceListener, TopicPartition

from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError
from energy_evaluator.infrastructure.ingestion import Feed, Ingestion, position


class Consumer(ConsumerRebalanceListener):  # type: ignore[misc]
    """一个主题一个订阅者，重分配后先按本地检查点定位。"""

    def __init__(
        self,
        feed: Feed,
        servers: tuple[str, ...],
        limit: int,
        ingestion: Ingestion,
        gate: asyncio.Lock,
    ) -> None:
        self.feed = feed
        self.ingestion = ingestion
        self.gate = gate
        self.limit = limit
        self.client = AIOKafkaConsumer(
            bootstrap_servers=list(servers),
            group_id="ee-" + feed.source,
            enable_auto_commit=False,
            auto_offset_reset="none",
            isolation_level="read_committed",
            max_poll_records=limit,
            max_partition_fetch_bytes=16 * 1024 * 1024,
        )
        self.client.subscribe(topics=[feed.topic], listener=self)
        self.active: dict[TopicPartition, int] = {}
        self.epoch = 0
        self.failed: Exception | None = None
        self.stopping = False
        self.processed = 0
        self.peak = 0

    async def on_partitions_revoked(self, revoked: set[TopicPartition]) -> None:
        """先阻断后续提交，再等当前本地事务结束。"""
        self.epoch += 1
        for tp in revoked:
            self.active.pop(tp, None)
        async with self.gate:
            pass

    async def on_partitions_assigned(self, assigned: set[TopicPartition]) -> None:
        if not assigned:
            return
        try:
            starts = await self.client.beginning_offsets(assigned)
            ends = await self.client.end_offsets(assigned)
            for tp in assigned:
                saved = await asyncio.to_thread(
                    position, self.ingestion.ledger, self.feed.source, tp.partition
                )
                committed = await self.client.committed(tp)
                if saved is None and committed is not None:
                    raise ConflictError("已有消费组缺少本地检查点")
                offset = starts[tp] if saved is None else saved[0]
                if not starts[tp] <= offset <= ends[tp]:
                    raise ConflictError("Kafka 保留范围不覆盖持久检查点")
                self.client.seek(tp, offset)
                self.active[tp] = self.epoch
        except Exception as exc:
            # aiokafka 对监听器异常仅记录日志，必须同步将主循环置为不可消费。
            self.failed = exc
            self.active.clear()

    async def run(self) -> None:
        """每次只持有一个受限抓取批，写入异常不再拉取。"""
        try:
            await self.client.start()
            while not self.stopping:
                if self.failed:
                    raise self.failed
                groups = await self.client.getmany(timeout_ms=300, max_records=self.limit)
                self.peak = max(self.peak, sum(map(len, groups.values())))
                for tp, messages in groups.items():
                    generation = self.active.get(tp)
                    if generation is None:
                        continue
                    for record in messages:
                        async with self.gate:
                            if self.stopping or generation != self.active.get(tp):
                                break
                            next_offset = await asyncio.to_thread(
                                self.ingestion.consume,
                                self.feed,
                                tp.partition,
                                record.offset,
                                record.key,
                                record.value,
                            )
                            self.processed += 1
                        if generation != self.active.get(tp):
                            break
                        await self.client.commit({tp: next_offset})
        finally:
            self.active.clear()
            await self.client.stop()
