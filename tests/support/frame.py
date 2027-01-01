"""按冻结布局穿过采集帧编解码边界。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from contracts import acquisition_frame as frame
from contracts.sample_batch import SampleBatch

if TYPE_CHECKING:
    from collector.application.batch_builder import PackedFrame


def route(batch: SampleBatch) -> str:
    return frame.subject(batch.wind_farm_id, batch.collector_id, batch.task_id, batch.device_id)


def layout(batch: SampleBatch) -> frame.Layout:
    return frame.Layout(
        batch.device_type,
        batch.device_config_id,
        batch.point_table_id,
        tuple(sorted(i.point_id for i in batch.samples)),
        farm=batch.wind_farm_id,
        collector=batch.collector_id,
    )


def wire(batch: SampleBatch) -> bytes:
    return frame.encode(
        batch.model_copy(
            update={"samples": tuple(sorted(batch.samples, key=lambda i: i.point_id))}
        ),
        max_samples=100000,
        max_bytes=16777216,
        ttl=min((item.max_staleness_ms or 500) for item in batch.samples),
    )


def roundtrip(batch: SampleBatch) -> SampleBatch:
    return frame.decode(
        route(batch),
        wire(batch),
        layout(batch),
        mode=batch.mode,
        max_samples=100000,
        max_bytes=16777216,
    )


def unpack(packed: PackedFrame) -> SampleBatch:
    """独立解码 Collector 实际交给发布队列的字节。"""
    return frame.decode(
        packed.route,
        packed.payload,
        packed.layout,
        mode="realtime" if packed.max_staleness_ms is not None else "reliable",
        max_samples=100000,
        max_bytes=16777216,
    )
