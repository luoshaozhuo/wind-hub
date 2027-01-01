"""Collector 按缓存点序直接编码设备采集帧。"""

from __future__ import annotations

import math
import re
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal

from contracts import acquisition_frame as frame
from contracts.ordered_values import micros
from contracts.sample_batch import validate_subject_token
from core.application import ProtocolSample


@dataclass(frozen=True, slots=True)
class PackedFrame:
    """队列只持有编码帧、共享布局及发布所需的批次信息。"""

    route: str
    layout: frame.Layout
    batch_id: str
    wind_farm_id: str
    task_id: str
    device_id: str
    sample_time: datetime
    received: datetime
    max_staleness_ms: int | None
    payload: bytes
    published_us: int = 0


def _columns(
    device_type: str, revision: str, table: str, names: tuple[str, ...], farm: str, collector: str
) -> tuple[frame.Layout, dict[str, int]]:
    validate_subject_token(device_type)
    if not re.fullmatch(r"pt_[0-9a-f]{64}", table) or not re.fullmatch(
        r"dev_[0-9a-f]{64}", revision
    ):
        raise ValueError("immutable point_table_id and device_config_id required")
    if any(not key.strip() or any(ord(c) < 32 or ord(c) == 127 for c in key) for key in names):
        raise ValueError("invalid point_id")
    layout = frame.Layout(
        device_type, revision, table, tuple(sorted(names, key=str.encode)), farm, collector
    )
    return layout, {key: i for i, key in enumerate(layout.names)}


class _Columns:
    """单线程复用最近一个点数的工作区，交付前复制为不可变编码。"""

    def __init__(self, size: int) -> None:
        self.values: list[float | int | bool | str | None] = [None] * size
        self.qualities = ["not_collected"] * size
        self.source: list[datetime | None] = [None] * size
        self.received: list[datetime | None] = [None] * size
        self.raw: list[bytes | None] = [None] * size

    def clear(self) -> None:
        for i in range(len(self.values)):
            self.values[i] = None
            self.qualities[i] = "not_collected"
            self.source[i] = self.received[i] = None
            self.raw[i] = None


class BatchBuilder:
    """Encode a complete device cycle in its immutable column order."""

    def __init__(
        self,
        *,
        site_id: str,
        collector_id: str,
        delivery: Literal["realtime", "reliable"],
        max_staleness_ms: int,
        max_samples_per_batch: int,
        max_batch_bytes: int,
        confirmed_tasks: frozenset[str] | None = None,
    ) -> None:
        if delivery not in {"realtime", "reliable"}:
            raise ValueError("unsupported delivery mode")
        if max_samples_per_batch <= 0 or max_batch_bytes <= 0:
            raise ValueError("batch limits must be positive")
        if (delivery == "realtime" or confirmed_tasks is not None) and max_staleness_ms <= 0:
            raise ValueError("realtime max_staleness_ms must be positive")
        self._site_id = validate_subject_token(site_id)
        self._scratch = threading.local()
        self._columns = lru_cache(maxsize=256)(_columns)
        self.collector_id = validate_subject_token(collector_id)
        self._delivery = delivery
        self._confirmed_tasks = confirmed_tasks
        self._staleness = max_staleness_ms
        self._max_samples = max_samples_per_batch
        self._max_bytes = max_batch_bytes

    def reconfigure(
        self, *, max_staleness_ms: int, max_samples_per_batch: int, max_batch_bytes: int
    ) -> None:
        if max_samples_per_batch <= 0 or max_batch_bytes <= 0:
            raise ValueError("batch limits must be positive")
        if (
            self._delivery == "realtime" or self._confirmed_tasks is not None
        ) and max_staleness_ms <= 0:
            raise ValueError("realtime staleness must be positive")
        self._staleness = max_staleness_ms
        self._max_samples = max_samples_per_batch
        self._max_bytes = max_batch_bytes
        self._columns.cache_clear()
        self._scratch = threading.local()

    def update_site(self, site_id: str) -> None:
        self._site_id = validate_subject_token(site_id)
        self._columns.cache_clear()
        self._scratch = threading.local()

    def requires_ack(self, task_id: str) -> bool:
        """打包有效期、诊断和发送使用相同的任务确认属性。"""
        if self._confirmed_tasks is not None:
            return task_id in self._confirmed_tasks
        return self._delivery == "reliable"

    def pack(
        self,
        device_id: str,
        samples: tuple[ProtocolSample, ...],
        *,
        device_type: str,
        point_table_id: str,
        task_id: str,
        device_config_id: str,
        sample_time: datetime,
        expected_point_ids: tuple[str, ...],
    ) -> list[PackedFrame]:
        if not expected_point_ids and not samples:
            return []
        n = len(expected_point_ids)
        if n > self._max_samples:
            raise ValueError("reliable full device sample exceeds max_samples")
        layout, positions = self._columns(
            device_type,
            device_config_id,
            point_table_id,
            expected_point_ids,
            self._site_id,
            self.collector_id,
        )
        route = frame.subject(self._site_id, self.collector_id, task_id, device_id)
        at = micros(sample_time)
        identity = frame.binding(self._site_id, self.collector_id, device_config_id)
        if (
            len(samples) == n
            and n
            and all(
                v.point_id == name
                and v.quality.value == "good"
                and v.timestamp == sample_time
                and v.receive_time == sample_time
                and v.raw_payload is None
                and type(v.value) is float
                and math.isfinite(v.value)
                for v, name in zip(samples, layout.names, strict=True)
            )
        ):
            published = micros(datetime.now(UTC))
            floats = tuple(v.value for v in samples if type(v.value) is float)
            payload = frame.encode_good_floats(
                route, identity, at, published, self._staleness, floats, self._max_bytes
            )
            return [
                PackedFrame(
                    route,
                    layout,
                    frame.origin(route, at),
                    self._site_id,
                    task_id,
                    device_id,
                    sample_time,
                    sample_time,
                    None if self.requires_ack(task_id) else self._staleness,
                    payload,
                    published,
                )
            ]
        buf: _Columns | None = getattr(self._scratch, "columns", None)
        if buf is None or len(buf.values) != n:
            buf = _Columns(n)
            self._scratch.columns = buf
        values, qualities = buf.values, buf.qualities
        source, received, raw = buf.source, buf.received, buf.raw
        try:
            for sample in samples:
                pos = positions.get(sample.point_id)
                if pos is None:
                    raise ValueError("acquired point is not in the immutable PointTable")
                if source[pos] is not None:
                    raise ValueError("duplicate point_id in acquisition batch")
                if isinstance(sample.value, bytes):
                    raise ValueError("RAW only allowed in raw_payload")
                values[pos] = sample.value
                qualities[pos] = sample.quality.value
                source[pos] = sample.timestamp
                received[pos] = sample.receive_time
                raw[pos] = sample.raw_payload
            payload = frame.encode_columns(
                route,
                identity,
                at,
                micros(datetime.now(UTC)),
                values=values,
                qualities=qualities,
                source=source,
                received=received,
                raw=raw,
                max_bytes=self._max_bytes,
                ttl=self._staleness,
            )
            return [
                PackedFrame(
                    route,
                    layout,
                    frame.origin(route, at),
                    self._site_id,
                    task_id,
                    device_id,
                    sample_time,
                    min(t or sample_time for t in received),
                    None if self.requires_ack(task_id) else self._staleness,
                    payload,
                )
            ]
        finally:
            buf.clear()
