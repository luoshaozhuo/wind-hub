"""Reliable Delivery source selection, settlement and retry policies."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from zlib import crc32

from contracts.sample_batch import SampleBatch, SampleItem
from contracts.sampling import selected_slot
from sink_service.domain.value_objects.outcome import BatchOutcome


@dataclass(frozen=True, slots=True)
class ReliableSelection:
    items: tuple[SampleItem, ...]
    key: bytes
    stripe: int
    filter_reason: str = ""

    @property
    def count(self) -> int:
        return len(self.items)


@dataclass(frozen=True, slots=True)
class SettlementDecision:
    delivered: int
    permanent: tuple[int, ...]
    unresolved: bool


def select_reliable(batch: SampleBatch, source: Mapping[str, Any]) -> ReliableSelection:
    """Apply the authoritative source selector, never untrusted NATS headers."""
    if batch.wind_farm_id != source["wind_farm_id"]:
        return ReliableSelection((), b"", 0, "wind_farm_mismatch")
    if batch.collector_id != source["collector_id"]:
        return ReliableSelection((), b"", 0, "collector_mismatch")
    device_points = source["points_by_device"]
    if batch.device_id not in device_points:
        return ReliableSelection((), b"", 0, "device_mismatch")
    if not device_points[batch.device_id]:
        raise ValueError("configured Device PointGroup is empty")
    if source.get("source_interval_ms") and not selected_slot(
        batch.sample_time, source["source_interval_ms"], source["sampling_multiplier"]
    ):
        return ReliableSelection((), b"", 0, "sampling_slot")
    # 完整行按历史点表验证，不用当前点组裁剪旧消息。
    key = f"{batch.wind_farm_id}:{batch.device_id}".encode()
    return ReliableSelection(batch.samples, key, crc32(key) % 128)


def classify_settlement(outcome: BatchOutcome, length: int, *, kafka: bool) -> SettlementDecision:
    """A terminal result requires confirmed delivery or explicit permanent evidence."""
    settled = set(outcome.settled)
    delivered = set(outcome.delivered)
    if (
        len(delivered) != len(outcome.delivered)
        or not delivered.issubset(settled)
        or len(settled) != len(outcome.settled)
        or any(not 0 <= index < length for index in settled)
    ):
        raise RuntimeError("Adapter returned invalid batch indexes")
    permanent = set(outcome.permanent)
    if len(permanent) != len(outcome.permanent) or not permanent.issubset(settled - delivered):
        raise RuntimeError("Adapter returned invalid permanent indexes")
    if permanent and kafka:
        raise RuntimeError("Kafka output cannot classify permanent point failures")
    return SettlementDecision(
        delivered=len(delivered),
        permanent=tuple(sorted(permanent)),
        unresolved=len(delivered | permanent) != length or bool(outcome.error and not permanent),
    )
