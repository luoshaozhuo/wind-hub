"""独立消费诊断主题，不参与可靠测量分区与原控制审计权限。"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections import Counter
from collections.abc import Awaitable, Callable
from typing import Any

from google.protobuf.message import DecodeError

from contracts import storage_service_pb2 as pb
from core.infrastructure.timing_stream import ROLES, TOPIC, decode, timing_key
from storage_service.infrastructure.adapters.outbound.control_trace import ControlTrace, _fields
from storage_service.infrastructure.adapters.outbound.tdengine_backend import TDengineBackend

_LOG = logging.getLogger(__name__)
Writer = Callable[[pb.ControlBatch], Awaitable[pb.ArchiveAck]]


async def consume_page(
    consumer: Any,
    write: Writer,
    farm: str,
    keys: dict[str, bytes],
    *,
    valid: Callable[[], bool] | None = None,
    next_report: dict[Any, float] | None = None,
) -> None:
    """整页有效项均结算后一次提交各分区，失败时由原组从已提交位置重读。"""

    def check_owner() -> None:
        task = asyncio.current_task()
        if task and task.cancelling():
            raise asyncio.CancelledError
        if valid is not None and not valid():
            raise RuntimeError("timing assignment revoked")

    pages = await consumer.getmany(timeout_ms=500, max_records=2048)
    check_owner()
    fetched = time.monotonic()
    deadline = fetched + 0.004
    offsets = {}
    batch = pb.ControlBatch()
    for partition, items in pages.items():
        if not items:
            continue
        rejected: Counter[str] = Counter()
        for item in items:
            if time.monotonic() >= deadline:
                await asyncio.sleep(0)
                check_owner()
                deadline = time.monotonic() + 0.004
            reason = "payload"
            try:
                if not isinstance(item.value, bytes):
                    raise ValueError("missing trace")
                reason = "signature_or_scope"
                row = decode(item.value, farm, keys)
                reason = "partition_key"
                if item.key != f"{farm}/{row.instance_id}/{row.device_id}".encode():
                    raise ValueError("invalid trace key")
                reason = "fields"
                _fields(row)
            except (ValueError, DecodeError):
                rejected[reason] += 1
                continue
            batch.records.append(row)
        if rejected:
            _LOG.warning(
                "Timing storage rejected=%d partition=%s reasons=%s",
                rejected.total(),
                partition,
                dict(rejected),
            )
        offsets[partition] = items[-1].offset + 1
    started = time.monotonic()
    if batch.records:
        ack = await write(batch)
        if len(ack.item_status) != len(batch.records) or any(
            s not in {"stored", "duplicate"} for s in ack.item_status
        ):
            raise RuntimeError("unsettled timing write")
    if offsets:
        check_owner()
        written = time.monotonic()
        try:
            await consumer.commit(offsets)
        except Exception:
            _LOG.warning("Timing commit outcome unknown next=%s", offsets)
            raise
        if next_report is not None:
            now = time.monotonic()
            elapsed = now - written
            for partition, offset in offsets.items():
                if now < next_report.get(partition, 0.0):
                    continue
                next_report[partition] = now + 10
                try:
                    high = consumer.highwater(partition)
                    lag = high - offset if high is not None else None
                except Exception:
                    high = lag = None
                _LOG.info(
                    "Timing page partition=%s first=%s committed_next=%s high=%s lag=%s "
                    "decode_ms=%.2f write_ms=%.2f commit_ms=%.2f",
                    partition,
                    pages[partition][0].offset,
                    offset,
                    high,
                    lag,
                    (started - fetched) * 1000,
                    (written - started) * 1000,
                    elapsed * 1000,
                )


async def run_consumer(
    backend: TDengineBackend,
    trace: ControlTrace,
    farms: set[str],
    service: str,
    *,
    stop: asyncio.Event | None = None,
) -> None:
    """诊断配置不完整时仅停用本消费者。"""
    brokers = os.getenv("WIND_HUB_TRACE_KAFKA")
    if not brokers:
        return
    farm = os.getenv("WIND_HUB_TRACE_FARM_ID", "")
    try:
        keys = {r: timing_key(r) for r in ROLES if os.getenv(f"WIND_HUB_TIMING_{r}_KEY")}
        if farm not in farms or not keys or len(set(keys.values())) != len(keys):
            raise ValueError("invalid timing scope")
    except ValueError:
        _LOG.error("Timing consumer disabled: invalid role keys or scope")
        return

    async def write(batch: pb.ControlBatch) -> pb.ArchiveAck:
        return await backend.run_trace(trace.append, batch)

    from aiokafka import AIOKafkaConsumer, ConsumerRebalanceListener

    class Ownership(ConsumerRebalanceListener):  # type: ignore[misc]
        generation = 0

        def guard(self) -> Callable[[], bool]:
            generation = self.generation
            return lambda: active() and self.generation == generation

        async def on_partitions_revoked(self, revoked: Any) -> None:
            self.generation += 1

        async def on_partitions_assigned(self, assigned: Any) -> None:
            pass

    stopping = stop if stop is not None else asyncio.Event()
    task = asyncio.current_task()

    def active() -> bool:
        # 驱动可能吞掉取消并返回空页，不能只依靠 CancelledError 退出。
        return not stopping.is_set() and not (task and task.cancelling())

    errors = 0
    while active():
        try:
            consumer = AIOKafkaConsumer(
                bootstrap_servers=brokers,
                group_id=f"wh-trace-{service}-{farm}",
                enable_auto_commit=False,
                auto_offset_reset="earliest",
                max_partition_fetch_bytes=2**20,
            )
            try:
                owner = Ownership()
                consumer.subscribe(topics=[TOPIC], listener=owner)
                await consumer.start()
                next_report: dict[Any, float] = {}
                while active():
                    await consume_page(
                        consumer,
                        write,
                        farm,
                        keys,
                        next_report=next_report,
                        valid=owner.guard(),
                    )
            finally:
                # 关闭异常不能覆盖外层取消，否则退避循环会在停机后重新订阅。
                try:
                    async with asyncio.timeout(0.5):
                        await consumer.stop()
                except Exception as exc:
                    _LOG.warning("Timing consumer close failed: %s", type(exc).__name__)
                    current = asyncio.current_task()
                    if current is not None and current.cancelling():
                        raise asyncio.CancelledError from exc
                    raise
        except Exception as exc:
            errors += 1
            if not errors & (errors - 1):
                _LOG.warning(
                    "Timing consumer unavailable count=%d error=%s", errors, type(exc).__name__
                )
        if active():
            try:
                await asyncio.wait_for(stopping.wait(), timeout=2)
            except TimeoutError:
                continue
