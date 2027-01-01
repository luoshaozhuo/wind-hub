"""Direct boundary tests for the Application-owned Collector BatchBuilder."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

import pytest

from collector.application.batch_builder import BatchBuilder
from contracts import acquisition_frame as frame
from contracts.ordered_values import micros
from core.application import ProtocolSample
from tests.support.frame import unpack

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def _builder(
    delivery: Literal["realtime", "reliable"] = "realtime", **overrides: int
) -> BatchBuilder:
    options = {
        "max_staleness_ms": 500,
        "max_samples_per_batch": 2,
        "max_batch_bytes": 1024 * 1024,
    }
    options.update(overrides)
    return BatchBuilder(
        site_id="farm-a",
        collector_id="collector-1",
        delivery=delivery,
        max_staleness_ms=options["max_staleness_ms"],
        max_samples_per_batch=options["max_samples_per_batch"],
        max_batch_bytes=options["max_batch_bytes"],
    )


def _sample(point_id: str, value: float | int | bool | str | None = 1.0) -> ProtocolSample:
    return ProtocolSample(point_id=point_id, value=value, timestamp=datetime.now(UTC))


DEVICE_TYPE = "wind_turbine"
# 合成语义身份：线协议只接受内容哈希 ID，不使用已退役的版本字符串。
POINT_TABLE = "pt_" + "a" * 64
DEVICE_CONFIG = "dev_" + "b" * 64


def _pack(
    builder: BatchBuilder,
    device_id: str,
    samples: tuple[ProtocolSample, ...],
    *,
    device_type: str,
    point_table_id: str,
    task_id: str,
):
    return builder.pack(
        device_id,
        samples,
        device_type=device_type,
        point_table_id=point_table_id,
        task_id=task_id,
        device_config_id=DEVICE_CONFIG,
        sample_time=datetime.now(UTC),
        expected_point_ids=tuple(dict.fromkeys(sample.point_id for sample in samples))
        or ("empty",),
    )


def test_full_frame_order_unique_identities_and_update_site() -> None:
    builder = _builder(max_samples_per_batch=5)
    batches = _pack(
        builder,
        "wtg-01",
        tuple(_sample(f"p{i}") for i in range(5)),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-wtg-01",
    )
    batches = [unpack(item) for item in batches]
    assert [len(batch.samples) for batch in batches] == [5]
    assert [item.point_id for batch in batches for item in batch.samples] == [
        f"p{i}" for i in range(5)
    ]
    sample_ids = [item.sample_id for batch in batches for item in batch.samples]
    assert len(set(sample_ids)) == 5
    assert len({batch.batch_id for batch in batches}) == 1
    original = batches[0]
    builder.update_site("farm-b")
    following = _pack(
        builder,
        "wtg-01",
        (_sample("next"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-wtg-01",
    )[0]
    assert original.wind_farm_id == "farm-a"
    assert following.wind_farm_id == "farm-b"


def test_empty_duplicate_and_oversized_single_sample_are_bounded() -> None:
    builder = _builder(max_samples_per_batch=100, max_batch_bytes=256)
    (frame,) = _pack(
        builder,
        "wtg-01",
        (),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-wtg-01",
    )
    assert unpack(frame).samples[0].quality == "not_collected"
    with pytest.raises(ValueError, match="duplicate point_id"):
        _pack(
            builder,
            "wtg-01",
            (_sample("same"), _sample("same")),
            device_type=DEVICE_TYPE,
            point_table_id=POINT_TABLE,
            task_id="task-wtg-01",
        )
    with pytest.raises(ValueError):
        _pack(
            builder,
            "wtg-01",
            (_sample("small"), _sample("large", "x" * 1024)),
            device_type=DEVICE_TYPE,
            point_table_id=POINT_TABLE,
            task_id="task-wtg-01",
        )


@pytest.mark.parametrize("limit", [0, -1])
def test_nonpositive_sample_limit_is_rejected(limit: int) -> None:
    with pytest.raises(ValueError, match="batch limits must be positive"):
        _builder(max_samples_per_batch=limit)


def test_nonpositive_byte_limit_is_rejected() -> None:
    with pytest.raises(ValueError, match="batch limits must be positive"):
        _builder(max_batch_bytes=0)


def test_realtime_staleness_and_reliable_identity_fields() -> None:
    realtime = _pack(
        _builder("realtime"),
        "wtg-01",
        (_sample("p"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-wtg-01",
    )[0]
    reliable = _pack(
        _builder("reliable"),
        "wtg-01",
        (_sample("p"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-wtg-01",
    )[0]
    realtime, reliable = unpack(realtime), unpack(reliable)
    assert realtime.task_id == reliable.task_id == "task-wtg-01"
    assert realtime.samples[0].max_staleness_ms == 500
    assert reliable.samples[0].max_staleness_ms is None
    assert realtime.point_table_id == POINT_TABLE and realtime.device_type == DEVICE_TYPE


def test_task_identity_is_not_derived_from_device_identity() -> None:
    builder = _builder()
    first = _pack(
        builder,
        "wtg-01",
        (_sample("p"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-wind-speed",
    )[0]
    second = _pack(
        builder,
        "wtg-01",
        (_sample("p"),),
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="task-power",
    )[0]
    assert first.device_id == second.device_id == "wtg-01"
    assert first.task_id == "task-wind-speed"
    assert second.task_id == "task-power"
    assert first.task_id != first.device_id
    assert second.task_id != second.device_id


def test_invalid_task_identity_fails_closed() -> None:
    with pytest.raises(ValueError):
        _pack(
            _builder(),
            "wtg-01",
            (_sample("p"),),
            device_type=DEVICE_TYPE,
            point_table_id=POINT_TABLE,
            task_id="task with space",
        )


def test_task_switch_rebuilds_layout_without_mutating_pending_frames() -> None:
    builder = _builder()

    def pack(task: str):
        return _pack(
            builder,
            "wtg-01",
            (_sample("p1"),),
            device_type=DEVICE_TYPE,
            point_table_id=POINT_TABLE,
            task_id=task,
        )[0]

    old = pack("task-a")
    assert old.layout is pack("task-a").layout
    builder.update_site("farm-a")
    new = pack("task-b")
    assert old.layout == new.layout
    assert old.layout is not new.layout
    assert old.task_id == "task-a" and new.task_id == "task-b"


def test_scratch_reuse_clears_partial_rows_after_error() -> None:
    builder = _builder()

    def build(*points: ProtocolSample):
        return builder.pack(
            "wtg-01",
            points,
            device_type=DEVICE_TYPE,
            point_table_id=POINT_TABLE,
            task_id="task",
            device_config_id=DEVICE_CONFIG,
            sample_time=datetime.now(UTC),
            expected_point_ids=("p0", "p1"),
        )[0]

    first = build(_sample("p0", 3.0), _sample("p1", 7.0))
    workspace = builder._scratch.columns
    with pytest.raises(ValueError, match="duplicate"):
        build(_sample("p0", 2.0), _sample("p0", 4.0))
    second = build(_sample("p1", 5.0))
    assert builder._scratch.columns is workspace
    assert workspace.values == [None, None] and workspace.raw == [None, None]
    assert [s.value for s in unpack(first).samples] == [3.0, 7.0]
    assert [s.value for s in unpack(second).samples] == [None, 5.0]


def test_good_float_fast_path_matches_general_encoding() -> None:
    import struct

    from contracts.ordered_values import encode_values

    stamp = datetime.now(UTC)
    at = micros(stamp)
    route = frame.subject("farm", "collector", "task", "device")
    assert route == "wh.hist.batch.task.device"
    identity = frame.binding("farm", "collector", "table")
    body = struct.pack(">qqIBqBqB", at, at, 500, 1, at, 1, at, 0)
    body += encode_values([1.0, -2.0], ["good", "good"])
    expected = frame._seal(route, identity, body) + body
    assert (
        expected
        == frame.encode_good_floats(route, identity, at, at, 500, (1.0, -2.0), 2048)
        == frame.encode_columns(
            route,
            identity,
            at,
            at,
            values=[1.0, -2.0],
            qualities=["good"] * 2,
            source=[stamp] * 2,
            received=[stamp] * 2,
            raw=[None] * 2,
            max_bytes=2048,
            ttl=500,
        )
    )


def test_mixed_column_spans_match_payload_and_reset() -> None:
    from datetime import timedelta

    from core.application.sample_columns import SampleColumns
    from core.domain.sample_value import Quality

    stamp = datetime.now(UTC)
    old = stamp - timedelta(milliseconds=9)
    columns = SampleColumns(("z", "b", "c", "a"))
    block = b"prefix\x01\x02\x03"
    columns.put("b", True, Quality.GOOD, old, stamp, block, 6, 1, device_clock=True)
    columns.put("a", -15, Quality.UNCERTAIN, stamp, stamp, block, 7, 2)
    columns.put("z", None, Quality.BAD, stamp, stamp)
    builder = _builder(max_samples_per_batch=4)
    packed = builder.pack(
        "d",
        columns,
        device_type=DEVICE_TYPE,
        point_table_id=POINT_TABLE,
        task_id="t",
        device_config_id=DEVICE_CONFIG,
        sample_time=stamp,
        expected_point_ids=columns.ids,
    )[0]
    columns.reset()
    assert len(columns) == 0 and not any(columns.device_clock) and not any(columns.raw)
    assert packed.payload == frame.encode_columns(
        packed.route,
        frame.binding("farm-a", "collector-1", DEVICE_CONFIG),
        micros(stamp),
        packed.published_us,
        values=[-15, True, None, None],
        qualities=["uncertain", "good", "not_collected", "bad"],
        source=[stamp, old, None, stamp],
        received=[stamp, stamp, None, stamp],
        raw=[b"\x02\x03", b"\x01", None, None],
        max_bytes=1048576,
        ttl=500,
    )


def test_four_byte_raw_spans_match_separate_wire_values() -> None:
    """同块、异块、非对齐起点和非连续列均保留原始字节序。"""
    stamp = datetime.now(UTC)
    args = ("wh.hist.batch.t.d", DEVICE_CONFIG, micros(stamp), micros(stamp))
    block = b"x0123456789ab"
    parts = [b"0123", b"4567", b"0123", b"ABCD"]

    def encode(raw: list[bytes], starts: list[int] | None = None) -> bytes:
        return frame.encode_columns(
            *args,
            values=[1.0, 2.0, 3.0, 4.0],
            qualities=["good"] * 4,
            source=[stamp] * 4,
            received=[stamp] * 4,
            raw=list(raw),
            raw_starts=starts,
            raw_sizes=[4] * 4 if starts is not None else None,
            max_bytes=4096,
            ttl=500,
        )

    blocks = [block, block, block, b"ABCD"]
    assert encode(blocks, [1, 5, 1, 0]) == encode(parts)
    for invalid in (-1, 10):
        with pytest.raises(ValueError, match="原始采集字节范围错误"):
            encode(blocks, [1, 5, invalid, 0])
