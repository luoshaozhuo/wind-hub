"""普通历史遥测的来源处置与独立目标写入。"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import logging
import time
from collections import deque
from datetime import UTC, datetime
from typing import Any

from contracts import acquisition_frame as frame
from sink_service.application.delivery_point import original_payload
from sink_service.application.history_buffer import HistoryBuffer, Record
from sink_service.application.latency_window import LatencyWindow
from sink_service.application.ports.reliable import ReliableIO, ReliableMessagePort, ReliableOutput
from sink_service.domain.services.reliable_policy import classify_settlement, select_reliable
from sink_service.domain.value_objects.delivery_definition import DeliveryDefinition
from sink_service.domain.value_objects.outcome import BatchOutcome

logger = logging.getLogger(__name__)


class ReliableDeliveryEngine:
    """每个分发任务只持有一条编码和输出路径。"""

    _definition: DeliveryDefinition
    _selector: dict[str, Any]
    _reliable: dict[str, Any]
    _nats: dict[str, Any]
    _config_hash: str
    _stop: asyncio.Event
    _adapter: ReliableOutput
    _data_level: str
    _active_io: bool
    _capacity_alarm: str
    _starvation_alarm: str
    _last_capacity_check: float
    _last_backlog_progress: float
    _backlog: int | None
    received_total: int
    received_batches_total: int
    acknowledged_batches_total: int
    rejected_batches_total: int
    input_values_total: int
    delivered_total: int
    failed_total: int
    write_success_total: int
    retry_total: int
    dlq_total: int
    dlq_invalid_batches_total: int
    filtered_ack_batches_total: int
    filtered_ack_values_total: int
    _confirmed_samples: deque[dict[str, str]]
    latency_window: LatencyWindow
    reliable_source_fetch_seconds_total: float
    reliable_source_fetch_operations_total: int
    reliable_encode_seconds_total: float
    reliable_encode_operations_total: int
    reliable_write_seconds_total: float
    reliable_write_operations_total: int
    reliable_source_ack_seconds_total: float
    reliable_source_ack_operations_total: int
    kafka_lock_seconds_total: float
    kafka_metadata_seconds_total: float
    kafka_submit_seconds_total: float
    kafka_confirm_seconds_total: float
    kafka_timed_writes_total: int
    quota_global_seconds_total: float
    quota_physical_seconds_total: float
    quota_native_seconds_total: float
    quota_timed_writes_total: int
    last_error: str

    def __init__(self, io: ReliableIO) -> None:
        self._io = io
        self.buffer: HistoryBuffer
        self._receipts: dict[int, tuple[str, str]] = {}
        self._wake = asyncio.Event()
        self._drain_until = 0.0
        self._submitted = False
        self._prefetching = False
        self._consuming = False
        self._writer_error = ""
        self._snapshot_error = ""
        self._file_seq: int | None = None
        self._file_retry = 0.0
        self.snapshot_admitted = 0
        self.snapshot_confirmed = 0
        self._snapshot_read = True
        self._last_replay = time.monotonic()

    async def _verify_target(self) -> None:
        raise NotImplementedError

    async def _read_snapshot(self) -> Record | None:
        raise NotImplementedError

    async def _checkpoint(self, rows: dict[int, tuple[str, str]]) -> None:
        """原子替换成功后才允许推进源确认。"""
        raise NotImplementedError

    async def _reclaim_confirmed(self) -> None:
        """持久化实现按同代 Durable 连续确认下界回收。"""

    async def _retry_pause(self, seconds: float) -> None:
        """A STOP must not wait for the full transient backoff."""
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._stop.wait(), timeout=seconds)

    async def _guard_disposition(self, message: ReliableMessagePort) -> None:
        """不能用新过滤规则或死信覆盖已有目标交付责任。"""
        if message.metadata.stream_sequence in self._receipts:
            raise RuntimeError("existing Kafka receipt requires matching projection")

    async def _admit(self, message: ReliableMessagePort) -> int | None:
        """返回过滤点数。仅明确的输入错误可登记拒收，内部异常交回来源。"""
        self.received_batches_total += 1
        try:
            layouts = self._selector.get("layouts") or {}
            if message.subject not in layouts:
                raise ValueError("未知采集任务或设备")
            batch = frame.decode(
                message.subject,
                message.data,
                layouts[message.subject],
                mode="reliable",
                max_samples=self._nats["max_samples_per_batch"],
                max_bytes=self._nats["max_batch_bytes"],
            )
            self.input_values_total += len(batch.samples)
            selected = select_reliable(batch, self._selector)
            if not selected.count:
                await self._guard_disposition(message)
                logger.info(
                    "Reliable zero-match ACK delivery=%s revision=%s reason=%s batch_values=%d",
                    self._definition.delivery_id,
                    self._config_hash,
                    selected.filter_reason,
                    len(batch.samples),
                )
                return len(batch.samples)
            if self._data_level == "raw":
                for sample in selected.items:
                    original_payload(sample)
            self.received_total += selected.count
            started = time.monotonic()
            try:
                records = await self._io._encode_kafka_wide(batch, selected.items)
            finally:
                self.reliable_encode_seconds_total += time.monotonic() - started
                self.reliable_encode_operations_total += 1
            if len(records) != 1:
                raise RuntimeError("one source cycle must encode exactly one Kafka record")
            r = Record(
                selected.key,
                selected.stripe,
                records[0],
                batch.sample_time.timestamp(),
                batch.device_id,
                selected.items[0].sample_id,
                selected.count,
                source=message,
            )
        except ValueError as exc:
            self.rejected_batches_total += 1
            await self._guard_disposition(message)
            await self._io._dead_letter(message, str(exc))
            return 0
        now = time.time()
        if not self.buffer.admit(r, now, late=now - r.event > self._reliable["buffer_seconds"]):
            self.rejected_batches_total += 1
            raise RuntimeError("reliable admission refused; retain source")
        self._wake.set()
        return None

    async def _receive(self, message: ReliableMessagePort, delay: float) -> bool:
        try:
            seq = message.metadata.stream_sequence
            if seq <= 0:
                raise RuntimeError("missing durable stream position")
            if seq in self.buffer.sources:
                # 重投不能越过原生写入，也不能创建第二份待发记录。
                await message.extend()
                return True
            filtered = await self._admit(message)
            if filtered is None:
                return True
        except Exception as exc:
            self.last_error = f"source preparation failed: {exc}"
            try:
                await message.retry(delay=delay)
            except Exception:
                logger.warning("source NAK unavailable", exc_info=True)
            return False
        return await self._ack(message, filtered)

    async def _ack(self, message: ReliableMessagePort, filtered: int = 0) -> bool:
        started = time.monotonic()
        try:
            await message.ack(timeout=min(5, self._reliable["ack_wait_seconds"] / 2))
        except Exception as exc:
            self.last_error = f"source ACK unknown: {exc}"
            return False
        finally:
            self.reliable_source_ack_seconds_total += time.monotonic() - started
            self.reliable_source_ack_operations_total += 1
        self.acknowledged_batches_total += 1
        self._last_backlog_progress = time.monotonic()
        if filtered:
            self.filtered_ack_batches_total += 1
            self.filtered_ack_values_total += filtered
        return True

    async def _process_window(self, messages: list[ReliableMessagePort], delay: float) -> bool:
        """来源接纳有界并发，已选择项由写入结果负责确认。"""
        ok = True
        for pos in range(0, len(messages), 32):
            # 停机后不再接纳下一组，未确认部分仍归原 Durable，保留当前组 ACK。
            if self._stop.is_set():
                return False
            results = await asyncio.gather(
                *(self._receive(m, delay) for m in messages[pos : pos + 32])
            )
            ok = all(results) and ok
        if ok:
            self.last_error = ""
        return ok

    def _record_write(self, outcome: BatchOutcome) -> None:
        if outcome.kafka_stage_seconds is not None:
            lock_s, metadata_s, submit_s, confirm_s = outcome.kafka_stage_seconds
            self.kafka_lock_seconds_total += lock_s
            self.kafka_metadata_seconds_total += metadata_s
            self.kafka_submit_seconds_total += submit_s
            self.kafka_confirm_seconds_total += confirm_s
            self.kafka_timed_writes_total += 1
        if outcome.quota_stage_seconds is not None:
            global_s, physical_s, native_s = outcome.quota_stage_seconds
            self.quota_global_seconds_total += global_s
            self.quota_physical_seconds_total += physical_s
            self.quota_native_seconds_total += native_s
            self.quota_timed_writes_total += 1
        self.write_success_total += outcome.successful_attempts
        self.failed_total += outcome.failed_attempts
        self.delivered_total += len(outcome.delivered)
        timestamp = datetime.now(UTC)
        for latency in outcome.successful_latencies_ms:
            self.latency_window.add(timestamp, latency)
        for latency, count in outcome.successful_latency_weights:
            self.latency_window.add(timestamp, latency, count=count)

    def _check_replay_starvation(self, now: float) -> None:
        """Expose sustained backlog without treating an unknown gauge as zero."""
        pending = self._backlog
        threshold = self._reliable["replay_starvation_alarm_seconds"]
        stale = (
            pending is not None and pending > 0 and now - self._last_backlog_progress >= threshold
        )
        if stale and not self._starvation_alarm:
            self._starvation_alarm = (
                "REPLAY_STARVATION: durable source backlog made no ACK progress"
            )
            logger.warning(
                "Reliable Delivery %s: replay backlog has no progress for %d seconds",
                self._definition.delivery_id,
                threshold,
            )
        elif not stale:
            self._starvation_alarm = ""

    async def _send(self, replay: bool) -> bool:
        buf = self.buffer
        records = list(buf.flight.values())
        groups: dict[tuple[bytes, int], list[int]] = {}
        positions = {j: r.stream_sequence for j, r in enumerate(records) if r.source}
        acknowledged: set[int] = set()
        held: set[int] = set()
        delivered: set[int] = set()
        rejected: dict[int, str] = {}
        errors: list[str] = []

        async def send(key: bytes, stripe: int, indices: list[int]) -> BatchOutcome:
            return await self._adapter.write_encoded_batch(
                tuple(records[i].payload for i in indices), key=key, stripe=stripe
            )

        self._active_io = True
        started = time.monotonic()
        try:
            await self._verify_target()
            # 验代可能跨过退出冻结点。此时记录仍未提交，不能在快照后再交给 Kafka。
            if self._stop.is_set() and time.monotonic() >= self._drain_until:
                buf.finish(set(), replay=replay)
                return False
            if len(self._receipts) + len(positions) > 2 * self._reliable["pull_max_messages"]:
                await self._reclaim_confirmed()
            window = self._receipts.copy()
            for j, r in enumerate(records):
                if j in positions:
                    seq = positions[j]
                    digest = hashlib.sha256(r.payload).hexdigest()
                    prior = window.get(seq)
                    if prior:
                        if prior == ("confirmed", digest):
                            acknowledged.add(j)
                        else:
                            held.add(j)
                            rejected[j] = "unknown"
                            errors.append("unresolved or conflicting Kafka write")
                        continue
                    window[seq] = ("pending", digest)
                groups.setdefault((r.key, r.stripe), []).append(j)
            if len(window) > 2 * self._reliable["pull_max_messages"]:
                raise RuntimeError("reliable receipt window exhausted")
            if window != self._receipts:
                await self._checkpoint(window)
                if self._stop.is_set() and time.monotonic() >= self._drain_until:
                    # 此处尚未调用适配器，撤回本次新增的写前凭据。
                    await self._checkpoint(self._receipts)
                    buf.finish(set(), replay=replay)
                    return False
                self._receipts = window
            self._submitted = True
            # 每个设备一个有序批次。分区队列由适配器串行排空，全部返回后再核对代次。
            results = await asyncio.gather(
                *(send(key, stripe, indices) for (key, stripe), indices in groups.items()),
                return_exceptions=True,
            )
            for indices, outcome in zip(groups.values(), results, strict=True):
                if isinstance(outcome, BaseException):
                    errors.append(str(outcome))
                    rejected.update(dict.fromkeys(indices, "unknown"))
                    continue
                classify_settlement(outcome, len(indices), kafka=True)
                delivered.update(indices[i] for i in outcome.delivered)
                if outcome.native_unknown:
                    rejected.update(dict.fromkeys(indices, "unknown"))
                elif len(indices) == 1 and outcome.error == "PERMANENT_KAFKA_RECORD_TOO_LARGE":
                    rejected[indices[0]] = "oversize"
                if outcome.error:
                    errors.append(outcome.error)
            if delivered or acknowledged:
                await self._verify_target()
            if positions:
                settled = window.copy()
                for j, seq in positions.items():
                    if j in delivered:
                        settled[seq] = ("confirmed", window[seq][1])
                    elif j not in acknowledged and j not in held and rejected.get(j) != "unknown":
                        del settled[seq]
                if settled != window:
                    await self._checkpoint(settled)
                    self._receipts = settled
                todo = sorted((delivered | acknowledged) & positions.keys())
                for start in range(0, len(todo), 32):
                    chunk = todo[start : start + 32]
                    batch = [records[j].source for j in chunk]
                    replies = await asyncio.gather(*(self._ack(m) for m in batch if m is not None))
                    for j, ok in zip(chunk, replies, strict=True):
                        if ok:
                            self._receipts.pop(positions[j], None)
                        else:
                            errors.append("Kafka confirmed, source ACK unknown")
                if todo:
                    await self._checkpoint(self._receipts.copy())
            for outcome in results:
                if isinstance(outcome, BatchOutcome):
                    self._record_write(outcome)
        except asyncio.CancelledError:
            # 取消等待不能证明 Kafka 未接收。已提交部分禁止进入退出快照。
            buf.finish(set(), replay=replay, discard="unknown" if self._submitted else "")
            raise
        except Exception as exc:
            self._writer_error = str(exc)
            # 原生写调用抛错不能证明 Broker 未接收；不可去重目标不得盲重发。
            buf.finish(set(), replay=replay, discard="unknown" if self._submitted else "")
            return False
        finally:
            self.reliable_write_seconds_total += time.monotonic() - started
            self.reliable_write_operations_total += 1
            self._submitted = False
            self._active_io = False
        if self._file_seq in buf.flight and list(buf.flight).index(self._file_seq) in delivered:
            self.snapshot_confirmed += 1
        for index in sorted(delivered):
            r = records[index]
            self._confirmed_samples.append(
                {
                    "device_id": r.device,
                    "sample_id": r.sample,
                    "delivery_id": self._definition.delivery_id,
                    "channel": "reliable",
                }
            )
        buf.finish(delivered | acknowledged, replay=replay, rejected=rejected)
        ok = len(delivered | acknowledged) == len(records) and not errors
        self._writer_error = "" if ok else next(iter(errors), "Kafka delivery incomplete")
        if replay and delivered:
            self._last_replay = time.monotonic()
        return ok

    def _advance_snapshot(self) -> None:
        raise NotImplementedError

    async def _prefetch(self) -> None:
        """文件校验与当前写入并行，每次至多预取一条。"""
        try:
            record = await self._read_snapshot()
            if record is not None:
                buf = self.buffer
                # 接纳和推进之间没有挂起点。过期记录由 admit 显式记账。
                if buf.admit(record, time.time(), late=True):
                    self._file_seq = buf.sequence
                    self.snapshot_admitted += 1
                    # 调度者已在异步预取时给内存历史一次机会。下次优先取此条，
                    # 避免单条文件记录排在全部内存历史之后，当前数据仍优先。
                    buf.history.move_to_end(buf.sequence, last=False)
                self._advance_snapshot()
                self._snapshot_read = True
        except OSError as exc:
            self._file_retry = time.monotonic() + self._reliable["retry_base_ms"] / 1000
            self._snapshot_read = True
            logger.warning("Snapshot read deferred: %s", exc)
        except Exception as exc:
            self._snapshot_error = str(exc)
        finally:
            self._prefetching = False
            self._wake.set()

    async def _write_loop(self) -> None:
        async with asyncio.TaskGroup() as tasks:
            await self._schedule_writes(tasks)

    async def _schedule_writes(self, tasks: asyncio.TaskGroup) -> None:
        """目标重连退避不占用源拉取任务。每轮回放前重新检查当前队列。"""
        buf = self.buffer
        base = self._reliable["retry_base_ms"] / 1000
        backoff = base
        while True:
            self._wake.clear()
            stop = self._stop.is_set()
            now = time.monotonic()
            if stop and (not buf or self._writer_error or now >= self._drain_until):
                return
            if (
                not stop
                and self._snapshot_read
                and not self._prefetching
                and now >= self._file_retry
                and self._file_seq not in buf.history
                and buf.replay_ready(now)
            ):
                try:
                    await self._verify_target()
                    if self._stop.is_set():
                        continue
                    self._snapshot_read = False
                    self._prefetching = True
                    tasks.create_task(self._prefetch())
                except Exception as exc:
                    self._writer_error = str(exc)
                    await self._retry_pause(backoff)
                    backoff = min(backoff * 2, self._reliable["retry_max_ms"] / 1000)
                    continue
            replay = buf.take(time.monotonic(), time.time(), draining=stop)
            if not buf.flight:
                if stop:
                    return
                wait = max(0.001, buf.next_replay - time.monotonic()) if buf.history else 1.0
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._wake.wait(), timeout=min(1, wait))
                continue
            if await self._send(replay):
                backoff = base
            elif stop:
                return
            else:
                self.retry_total += 1
                await self._retry_pause(backoff)
                backoff = min(backoff * 2, self._reliable["retry_max_ms"] / 1000)
            await asyncio.sleep(0)

    async def _run(self) -> None:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self._write_loop())
            self._consuming = True
            try:
                await self._consume()
            finally:
                self._consuming = False
                self._stop.set()
                self._wake.set()

    async def _consume(self) -> None:
        base_backoff = self._reliable["retry_base_ms"] / 1000
        max_backoff = self._reliable["retry_max_ms"] / 1000
        backoff = base_backoff
        while not self._stop.is_set():
            now = time.monotonic()
            self._check_replay_starvation(now)
            fetch_started = time.monotonic()
            try:
                messages = await self._io._fetch_messages()
            except TimeoutError:
                continue
            except Exception as exc:
                self.last_error = str(exc)
                self.retry_total += 1
                await self._retry_pause(min(backoff, max_backoff))
                backoff = min(backoff * 2, max_backoff)
                continue

            if messages:
                self.reliable_source_fetch_seconds_total += time.monotonic() - fetch_started
                self.reliable_source_fetch_operations_total += len(messages)

                success = await self._process_window(messages, min(backoff, max_backoff))
                del messages
                if success:
                    backoff = base_backoff
                else:
                    await self._retry_pause(min(backoff, max_backoff))
                    backoff = min(backoff * 2, max_backoff)
