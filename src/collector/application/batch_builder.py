"""Collector 按缓存点序直接编码设备采集帧。"""

from __future__ import annotations

import re
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal

from contracts import acquisition_frame as frame
from contracts.ordered_values import micros
from contracts.sample_batch import validate_subject_token
from core.application import ProtocolSample
from core.application.sample_columns import SampleBatchInput, SampleColumns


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
) -> frame.Layout:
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
    return layout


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

    def columns(self, ids: tuple[str, ...], samples: Sequence[ProtocolSample]) -> SampleColumns:
        """主动读取和通用驱动的样本在同步编码期间借用线程内工作区。"""
        buf: SampleColumns | None = getattr(self._scratch, "columns", None)
        if buf is None or buf.ids != ids:
            buf = SampleColumns(ids)
            self._scratch.columns = buf
        else:
            buf.reset()
        for sample in samples:
            if sample.point_id not in buf.positions:
                raise ValueError("acquired point is not in the immutable PointTable")
            if isinstance(sample.value, bytes):
                raise ValueError("RAW only allowed in raw_payload")
            buf.put(
                sample.point_id,
                sample.value,
                sample.quality,
                sample.timestamp,
                sample.receive_time,
                sample.raw_payload,
                0,
                len(sample.raw_payload or b""),
                device_clock=sample.timestamp_source == "device",
            )
        return buf

    def pack(
        self,
        device_id: str,
        samples: SampleBatchInput,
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
        layout = self._columns(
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
        owned = not isinstance(samples, SampleColumns)
        try:
            columns = (
                samples
                if isinstance(samples, SampleColumns)
                else self.columns(expected_point_ids, samples)
            )
            if columns.names != layout.names:
                raise ValueError("采集列与冻结点表不一致")
            published = micros(datetime.now(UTC))
            payload = frame.encode_columns(
                route,
                identity,
                at,
                published,
                values=columns.values,
                qualities=columns.qualities,
                source=columns.source,
                received=columns.received,
                raw=columns.raw,
                raw_starts=columns.starts,
                raw_sizes=columns.sizes,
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
                    columns.earliest(sample_time),
                    None if self.requires_ack(task_id) else self._staleness,
                    payload,
                    published,
                )
            ]
        finally:
            if owned and hasattr(self._scratch, "columns"):
                self._scratch.columns.reset()
