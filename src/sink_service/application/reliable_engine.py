"""Reliable Delivery Application state machine and terminal batch decisions."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from contracts import acquisition_frame as frame
from sink_service.application.delivery_point import original_payload
from sink_service.application.latency_window import LatencyWindow
from sink_service.application.ports.reliable import ReliableIO, ReliableMessagePort, ReliableOutput
from sink_service.domain.services.reliable_policy import classify_settlement, select_reliable
from sink_service.domain.value_objects.delivery_definition import DeliveryDefinition
from sink_service.domain.value_objects.outcome import BatchOutcome

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class _Source:
    """仅在当前拉取批次内保留源责任和对应的 Kafka 位置。"""

    message: ReliableMessagePort
    staged: bool = False
    submitted: bool = False
    payload: bytes = b""
    sample_id: str = ""
    device_id: str = ""
    filtered: int = 0
    terminal: bool = False
    finished: bool = False
    error: str = ""


class ReliableDeliveryEngine:
    """One Delivery owns source acknowledgement, retries, DLQ and target settlement."""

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
    _next_replay_at: float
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
        self.checkpoint: Callable[[], Awaitable[None]] | None = None
        self._window: list[_Source] = []
        self._unresolved: list[_Source] = []

    async def _verify_target(self) -> None:
        """可靠实现必须验证目标代次。"""
        raise NotImplementedError

    def _requires_readback(self, message: ReliableMessagePort) -> bool:
        return False

    async def _previously_written(self, message: ReliableMessagePort, payload: bytes) -> bool:
        """未提供受控恢复证据时按正常交付流程处理。"""
        return False

    async def _retry_pause(self, seconds: float) -> None:
        """A STOP must not wait for the full transient backoff."""
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._stop.wait(), timeout=seconds)

    async def _renew(self, sources: list[_Source]) -> None:
        """包括排队、历史映射和死信发布阶段，未结算的整批均须续约。"""
        while True:
            await asyncio.sleep(self._reliable["ack_wait_seconds"] / 3)
            for item in sources:
                if not item.finished:
                    try:
                        await item.message.extend()
                    except Exception:
                        logger.warning("JetStream lease renewal failed", exc_info=True)

    async def _reject(self, item: _Source, reason: str) -> None:
        # 死信确认不构成 Kafka 成功样本。
        item.sample_id = ""
        self.rejected_batches_total += 1
        try:
            await self._io._dead_letter(item.message, reason)
        except Exception as exc:
            item.error = f"DLQ_BLOCKED: {exc}"
        else:
            item.terminal = True

    async def _prepare(self, item: _Source, groups: dict[tuple[bytes, int], list[_Source]]) -> None:
        """一个源批只编码一条完整设备记录，不保留整窗解码后的点对象。"""
        message = item.message
        self.received_batches_total += 1
        protected = self._requires_readback(message)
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
                if protected:
                    raise RuntimeError("recovery record no longer matches selector")
                logger.info(
                    "Reliable zero-match ACK delivery=%s revision=%s reason=%s batch_values=%d",
                    self._definition.delivery_id,
                    self._config_hash,
                    selected.filter_reason,
                    len(batch.samples),
                )
                item.filtered = len(batch.samples)
                item.terminal = True
                return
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
            item.payload = records[0]
            item.sample_id = selected.items[0].sample_id
            item.device_id = batch.device_id
            if protected and await self._previously_written(message, item.payload):
                item.terminal = True
                return
            groups.setdefault((selected.key, selected.stripe), []).append(item)
        except ValueError as exc:
            if protected:
                item.error = f"recovery source invalid: {exc}"
            else:
                await self._reject(item, str(exc))
        except Exception as exc:
            item.error = f"source preparation failed: {exc}"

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

    async def _write_group(self, key: bytes, stripe: int, items: list[_Source]) -> None:
        """按设备提交完整序列。超时只报告 UNKNOWN，不取消仍持有设备的原生写入。"""
        started = time.monotonic()
        try:
            if self._stop.is_set():
                return
            for item in items:
                item.submitted = True
            task = asyncio.create_task(
                self._adapter.write_encoded_batch(
                    tuple(item.payload for item in items), key=key, stripe=stripe
                )
            )
            done, _ = await asyncio.wait({task}, timeout=self._reliable["write_timeout_ms"] / 1000)
            if not done:
                self.last_error = "KAFKA_CONFIRM_UNKNOWN: awaiting owned write"
                logger.warning(
                    "Kafka confirmation timeout delivery=%s device=%s first=%s last=%s count=%d",
                    self._definition.delivery_id,
                    items[0].device_id,
                    items[0].sample_id,
                    items[-1].sample_id,
                    len(items),
                )
            outcome: BatchOutcome = await asyncio.shield(task)
            classify_settlement(outcome, len(items), kafka=True)
            self._record_write(outcome)
            if not done or outcome.native_unknown:
                logger.warning(
                    "Kafka settlement delivery=%s device=%s first=%s "
                    "confirmed=%d/%d unknown=%s reason=%s",
                    self._definition.delivery_id,
                    items[0].device_id,
                    items[0].sample_id,
                    len(outcome.delivered),
                    len(items),
                    outcome.native_unknown,
                    outcome.error[:256],
                )
        except Exception as exc:
            for item in items:
                item.error = f"Kafka write failed: {exc}"
                if item.submitted:
                    self._unresolved.append(item)
            return
        finally:
            self.reliable_write_seconds_total += time.monotonic() - started
            self.reliable_write_operations_total += 1
        for index in outcome.delivered:
            items[index].terminal = True
        for item in items:
            if not item.terminal:
                item.error = outcome.error or "unconfirmed Kafka source record"
                if outcome.native_unknown:
                    # 物理端点已隔离，源退回后仍须为停机交接保留本窗口的责任。
                    self._unresolved.append(item)
        # 只有确定的尺寸拒绝才允许逐条复核，不能把共享 Builder 的失败扩散到邻项。
        if not outcome.native_unknown and all(
            part == "PERMANENT_KAFKA_RECORD_TOO_LARGE" for part in outcome.error.split("; ")
        ):
            for item in items:
                if item.terminal:
                    continue
                if len(items) == 1:
                    await self._reject(
                        item, "permanent Kafka Record exceeds Broker/Builder capacity"
                    )
                elif not self._stop.is_set():
                    await self._write_group(key, stripe, [item])

    async def _source_floor(self) -> int:
        raise RuntimeError("no verified source epoch")

    async def _recover_ack(self) -> bool:
        """仅补同代已交付记录的源确认。目标结果未知时保持原责任。"""
        if not self._unresolved or any(not i.terminal or not i.submitted for i in self._unresolved):
            return False
        self._active_io = True
        try:
            await self._verify_target()
            floor = await self._source_floor()
            for item in tuple(self._unresolved):
                if self._stop.is_set():
                    return False
                seq = item.message.metadata.stream_sequence
                if type(seq) is not int or seq <= 0:
                    raise RuntimeError("invalid source sequence")
                if seq > floor:
                    await item.message.ack(timeout=5)
                self._record_ack(item)
                self._unresolved.remove(item)
            self.last_error = ""
            return True
        except Exception as exc:
            self.retry_total += 1
            self.last_error = f"source ACK recovery pending: {exc}"
            return False
        finally:
            self._active_io = False

    async def _settle(self, item: _Source, delay: float) -> None:
        """只确认当前源消息，失败或回执丢失时允许 Broker 重投。"""
        if not item.terminal:
            try:
                await item.message.retry(delay=delay)
            except Exception as exc:
                item.error = f"{item.error}; NAK unresolved: {exc}"
            finally:
                item.finished = True
            return
        started = time.monotonic()
        try:
            await item.message.ack(timeout=5)
        except Exception as exc:
            if item.submitted:
                # Kafka 已接手而源 ACK 不明，不允许下一窗再次物理写入。
                self._unresolved.append(item)
            item.error = f"source ACK unknown: {exc}"
            return
        finally:
            item.finished = True
            self.reliable_source_ack_seconds_total += time.monotonic() - started
            self.reliable_source_ack_operations_total += 1
        self._record_ack(item)

    def _record_ack(self, item: _Source) -> None:
        item.error = ""
        self.acknowledged_batches_total += 1
        self._last_backlog_progress = time.monotonic()
        if item.filtered:
            self.filtered_ack_batches_total += 1
            self.filtered_ack_values_total += item.filtered
        if item.sample_id:
            self._confirmed_samples.append(
                {
                    "device_id": item.device_id,
                    "sample_id": item.sample_id,
                    "delivery_id": self._definition.delivery_id,
                    "channel": "reliable",
                }
            )

    async def _process_window(self, messages: list[ReliableMessagePort], delay: float) -> bool:
        """只持有一窗，按源消息独立映射结果，批间限速避免逐条 sleep。"""
        if self._stop.is_set():
            for message in messages:
                await self._return_unstarted(message)
            return False
        sources = [_Source(message) for message in messages]
        self._backlog = messages[-1].metadata.num_pending + len(messages)
        now = datetime.now(UTC)
        replay = sum(
            m.metadata.num_delivered > 1 or (now - m.metadata.timestamp).total_seconds() > 5
            for m in messages
        )
        if replay:
            self._next_replay_at = (
                time.monotonic() + replay / self._reliable["replay_max_rate_per_second"]
            )
        heartbeat = asyncio.create_task(self._renew(sources))
        self._window = sources
        self._active_io = True
        try:
            groups: dict[tuple[bytes, int], list[_Source]] = {}
            for index, item in enumerate(sources):
                if index % 8 == 0:
                    await asyncio.sleep(0)
                if self._stop.is_set():
                    break
                await self._prepare(item, groups)
                if item.error and self._requires_readback(item.message):
                    groups.clear()
                    break
            if groups and not self._stop.is_set():
                try:
                    await self._verify_target()
                    if self.checkpoint is not None:
                        for group in groups.values():
                            for item in group:
                                item.staged = True
                        await self.checkpoint()
                except Exception as exc:
                    for group in groups.values():
                        for item in group:
                            item.error = f"Kafka identity unavailable: {exc}"
                    groups.clear()
            if groups and not self._stop.is_set():
                await asyncio.gather(
                    *(
                        self._write_group(key, stripe, items)
                        for (key, stripe), items in groups.items()
                    )
                )
            if any(item.terminal and item.payload for item in sources):
                try:
                    await self._verify_target()
                except Exception as exc:
                    for item in sources:
                        if item.terminal and item.payload:
                            item.terminal = False
                            item.error = f"Kafka confirmation generation unknown: {exc}"
                            if item.submitted:
                                self._unresolved.append(item)
            for start in range(0, len(sources), 64):
                await asyncio.gather(
                    *(
                        self._settle(item, 0 if self._stop.is_set() else delay)
                        for item in sources[start : start + 64]
                    )
                )
        finally:
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)
            self._active_io = False
            self._window = []
        errors = [item.error for item in sources if item.error]
        self._backlog = messages[-1].metadata.num_pending + len(errors)
        self.retry_total += len(errors)
        self.last_error = errors[0] if errors else ""
        return not errors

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

    @staticmethod
    async def _return_unstarted(message: ReliableMessagePort) -> None:
        """停机时归还已拉取但尚未交付的消息，失败时保留 Broker 的超时重投。"""
        try:
            await message.retry(delay=0)
        except Exception:
            logger.warning("Unable to return unstarted source message on stop", exc_info=True)

    async def _run(self) -> None:
        """每个 Durable 串行拉取，失败后暂停，空批不增加退避。"""
        self._next_replay_at = 0.0
        config = self._reliable
        base_backoff = config["retry_base_ms"] / 1000
        max_backoff = config["retry_max_ms"] / 1000
        backoff = base_backoff
        while not self._stop.is_set():
            if self._unresolved:
                if any(not item.terminal for item in self._unresolved):
                    await self._stop.wait()
                    return
                if not await self._recover_ack():
                    await self._retry_pause(min(backoff, max_backoff))
                    backoff = min(backoff * 2, max_backoff)
                    continue
                backoff = base_backoff
            now = time.monotonic()
            self._check_replay_starvation(now)
            if now - self._last_capacity_check >= 10:
                self._last_capacity_check = now
                await self._io._check_capacity()
            remaining = self._next_replay_at - time.monotonic()
            if remaining > 0:
                await self._retry_pause(remaining)
                if self._stop.is_set():
                    return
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
