"""按冻结布局穿过采集帧编解码边界。"""

from contracts import acquisition_frame as frame
from contracts.sample_batch import SampleBatch


def route(batch: SampleBatch) -> str:
    return frame.subject(batch.wind_farm_id, batch.collector_id, batch.task_id, batch.device_id)


def layout(batch: SampleBatch) -> frame.Layout:
    return frame.Layout(
        batch.device_type,
        batch.device_config_id,
        batch.point_table_id,
        tuple(sorted(i.point_id for i in batch.samples)),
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
