"""EE 独立 Kafka 消费组。只提交已持久化的连续前缀。"""

from __future__ import annotations

import asyncio
import logging
import traceback
from contextlib import suppress

from aiokafka import AIOKafkaConsumer, ConsumerRebalanceListener, ConsumerRecord, TopicPartition
from aiokafka.errors import CommitFailedError, KafkaError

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
        self.servers = servers
        self.client = self._new_client()
        self.active: dict[TopicPartition, int] = {}
        self._assigned = asyncio.Event()
        self._poll: (
            asyncio.Task[dict[TopicPartition, list[ConsumerRecord[bytes, bytes]]]] | None
        ) = None
        self.epoch = 0
        self.failed: Exception | None = None
        self.stopping = False
        self._stop = asyncio.Event()
        self.positions: dict[int, int] = {}
        self.processed = 0
        self.peak = 0

    def _new_client(self) -> AIOKafkaConsumer:
        servers, feed, limit = self.servers, self.feed, self.limit
        client = AIOKafkaConsumer(
            bootstrap_servers=list(servers),
            group_id="ee-" + feed.source,
            enable_auto_commit=False,
            auto_offset_reset="none",
            isolation_level="read_committed",
            max_poll_records=limit,
            max_partition_fetch_bytes=16 * 1024 * 1024,
        )
        client.subscribe(topics=[feed.topic], listener=self)
        return client

    async def on_partitions_revoked(self, revoked: set[TopicPartition]) -> None:
        """先阻断后续提交，再等当前本地事务结束。"""
        self.epoch += 1
        self._assigned.clear()
        self.active.clear()
        # 旧拉取可能在新分配公布后、定位完成前返回，不能让它跨代读取。
        if self._poll is not None:
            self._poll.cancel()
        async with self.gate:
            pass

    async def on_partitions_assigned(self, assigned: set[TopicPartition]) -> None:
        epoch = self.epoch
        if not assigned:
            return
        try:
            starts = await self.client.beginning_offsets(assigned)
            ends = await self.client.end_offsets(assigned)
            offsets: dict[TopicPartition, int] = {}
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
                offsets[tp] = offset
            if epoch != self.epoch or self.stopping:
                return
            # 所有检查点通过后一次性开放消费，避免部分分区提前进入 READY。
            for tp, offset in offsets.items():
                self.client.seek(tp, offset)
            self.positions = {tp.partition: offset for tp, offset in offsets.items()}
            self.active = dict.fromkeys(assigned, self.epoch)
        except Exception as exc:
            if epoch != self.epoch:
                return
            # aiokafka 对监听器异常仅记录日志，必须同步将主循环置为不可消费。
            self.failed = exc
            self.active.clear()
        self._assigned.set()

    async def run(self) -> None:
        """仅对瞬态传输或再均衡异常重建订阅；新代必须重新验证本地进度。"""
        delay = 0.25
        while not self.stopping:
            processed = self.processed
            try:
                await self._session()
                return
            except Exception as exc:
                if self.stopping:
                    return
                self.failed = exc
                retry = isinstance(exc, TimeoutError | CommitFailedError) or (
                    isinstance(exc, KafkaError) and bool(exc.retriable)
                )
                chain: list[tuple[str, list[tuple[str, int | None]]]] = []
                cause: BaseException | None = exc
                while cause is not None and len(chain) < 8:
                    frames = traceback.extract_tb(cause.__traceback__)
                    chain.append(
                        (type(cause).__name__, [(frame.name, frame.lineno) for frame in frames])
                    )
                    cause = cause.__cause__ or cause.__context__
                logging.getLogger(__name__).error(
                    "EE input source=%s positions=%s retry=%s chain=%s",
                    self.feed.source,
                    self.positions,
                    retry,
                    chain,
                )
                if not retry:
                    raise
                if self.processed > processed:
                    delay = 0.25
                try:
                    await asyncio.wait_for(self._stop.wait(), delay)
                    return
                except TimeoutError:
                    if self.stopping:
                        return
                delay = min(8.0, delay * 2)
                self.epoch += 1
                self._assigned.clear()
                self.failed = None
                self.client = self._new_client()

    def stop(self) -> None:
        self.stopping = True
        self._stop.set()

    async def _session(self) -> None:
        """每次只持有一个受限抓取批，写入异常不再拉取。"""
        try:
            await self.client.start()
            while not self.stopping:
                if self.failed:
                    raise self.failed
                if not self.active:
                    # 与正常拉取保持相同的停机检查周期，超时绝不开放消费。
                    with suppress(TimeoutError):
                        await asyncio.wait_for(self._assigned.wait(), timeout=0.3)
                    continue
                epoch = self.epoch
                self._poll = asyncio.create_task(
                    self.client.getmany(timeout_ms=300, max_records=self.limit)
                )
                try:
                    groups = await self._poll
                except asyncio.CancelledError:
                    owner = asyncio.current_task()
                    if epoch == self.epoch or owner is None or owner.cancelling():
                        raise
                    continue
                finally:
                    self._poll = None
                if epoch != self.epoch:
                    continue
                self.peak = max(self.peak, sum(map(len, groups.values())))
                # 同分区多条表示有后续轮次，历史操作不得在两轮提交之间抢占。
                queued = any(len(batch) > 1 for batch in groups.values())
                with self.ingestion.ledger.online_batch(queued):
                    await self._deliver(groups, epoch)
        except BaseException as primary:
            self.active.clear()
            try:
                await self.client.stop()
            except Exception as cleanup:
                # 清理错误不可覆盖首抛，尤其不能把数据冲突降级为可重试的连接错误。
                if isinstance(primary, asyncio.CancelledError):
                    raise primary from cleanup
                raise BaseExceptionGroup(
                    "EE input and session release failed", [primary, cleanup]
                ) from primary
            raise
        else:
            self.active.clear()
            await self.client.stop()

    async def _deliver(
        self, groups: dict[TopicPartition, list[ConsumerRecord[bytes, bytes]]], epoch: int
    ) -> None:
        """各分区轮流落一条，再一次提交该轮所有连续位点。换代时丢弃旧轮确认。"""
        active = {tp: iter(records) for tp, records in groups.items() if records}
        while active:
            partitions: list[TopicPartition] = []
            records: list[tuple[int, int, bytes, bytes]] = []
            for tp in tuple(active):
                record = next(active[tp], None)
                if record is None:
                    del active[tp]
                    continue
                partitions.append(tp)
                records.append((tp.partition, record.offset, record.key, record.value))
            if not records:
                break
            async with self.gate:
                if (
                    self.stopping
                    or self.epoch != epoch
                    or any(self.active.get(tp) != epoch for tp in partitions)
                ):
                    return
                ledger = self.ingestion.ledger
                ledger.online.set()
                try:
                    positions = await asyncio.get_running_loop().run_in_executor(
                        ledger.writer, self.ingestion.consume_round, self.feed, records
                    )
                finally:
                    ledger.online.clear()
                offsets = dict(zip(partitions, positions, strict=True))
                self.positions.update({tp.partition: n for tp, n in offsets.items()})
                self.processed += len(offsets)
            if self.epoch != epoch or any(self.active.get(tp) != epoch for tp in offsets):
                return
            await self.client.commit(offsets)
