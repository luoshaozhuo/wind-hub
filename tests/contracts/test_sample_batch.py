"""采集帧绑定、完整性、容量及数值边界。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from contracts import acquisition_frame as frame
from contracts.sample_batch import (
    SampleBatch,
    SampleItem,
    validate_subject_token,
)
from tests.support.frame import layout, roundtrip, route, wire

pytestmark = [pytest.mark.module, pytest.mark.invalid_input]

# 合成语义身份；线协议只接受内容哈希 ID，不使用已退役的版本字符串。
_PT_ID = "pt_" + "a" * 64
_DEV_ID = "dev_" + "b" * 64

_AWARE = datetime(2026, 11, 8, 12, 0, tzinfo=UTC)


def _item(
    point_id: str = "turbine.power",
    sample_id: str = "s-0001",
    *,
    value: object = 1200,
    staleness: int | None = 500,
    sample_time: datetime = _AWARE,
) -> SampleItem:
    return SampleItem(
        point_id=point_id,
        sample_id=sample_id,
        value=value,
        quality="good",
        sample_time=sample_time,
        max_staleness_ms=staleness,
    )


def _batch(
    *,
    mode: str = "realtime",
    samples: tuple[SampleItem, ...] | None = None,
    batch_id: str = "batch-0001",
    publish_time: datetime = _AWARE,
) -> SampleBatch:
    return SampleBatch(
        batch_id=batch_id,
        mode=mode,  # type: ignore[arg-type]
        wind_farm_id="farm-a",
        collector_id="collector-1",
        task_id="wtg-01",
        device_type="wind_turbine",
        device_id="wtg-01",
        point_table_id=_PT_ID,
        device_config_id=_DEV_ID,
        sample_time=_AWARE,
        publish_time=publish_time,
        samples=samples if samples is not None else (_item(),),
    )


def test_realtime_requires_max_staleness_on_every_sample() -> None:
    with pytest.raises(ValidationError, match="max_staleness"):
        _batch(mode="realtime", samples=(_item(staleness=None),))


def test_reliable_forbids_max_staleness_on_every_sample() -> None:
    reliable_item = _item(staleness=None)
    batch = _batch(mode="reliable", samples=(reliable_item,))
    assert route(batch).startswith("wh.hist.batch.")
    with pytest.raises(ValidationError, match="max_staleness"):
        _batch(mode="reliable", samples=(_item(staleness=500),))


@pytest.mark.parametrize(
    "token",
    ["farm a", "farm.a", "farm*a", "farm>a", "farm\ta", "farm\x00a", "farm\x7fa", ""],
)
def test_subject_identity_tokens_reject_unsafe_components(token: str) -> None:
    with pytest.raises((ValueError, ValidationError)):
        validate_subject_token(token)


@pytest.mark.parametrize("field", ["wind_farm_id", "collector_id", "task_id", "device_id"])
def test_batch_identity_fields_use_subject_validation(field: str) -> None:
    kwargs: dict[str, object] = {
        "batch_id": "b1",
        "mode": "realtime",
        "wind_farm_id": "farm-a",
        "collector_id": "collector-1",
        "task_id": "wtg-01",
        "device_type": "wind_turbine",
        "device_id": "wtg-01",
        "point_table_id": _PT_ID,
        "device_config_id": _DEV_ID,
        "sample_time": _AWARE,
        "publish_time": _AWARE,
        "samples": (_item(),),
    }
    kwargs[field] = "bad token"
    with pytest.raises((ValueError, ValidationError)):
        SampleBatch(**kwargs)


def test_point_id_may_contain_dots_but_not_control_characters() -> None:
    dotted = _item(point_id="root.branch.leaf")
    assert dotted.point_id == "root.branch.leaf"
    with pytest.raises(ValidationError):
        _item(point_id="root\x01leaf")
    with pytest.raises(ValidationError):
        _item(point_id="   ")


def test_duplicate_point_id_within_batch_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate point_id"):
        _batch(samples=(_item(point_id="p", sample_id="s1"), _item(point_id="p", sample_id="s2")))


def test_duplicate_sample_id_within_batch_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate sample_id"):
        _batch(samples=(_item(point_id="p1", sample_id="s"), _item(point_id="p2", sample_id="s")))


def test_empty_batch_rejected() -> None:
    with pytest.raises(ValidationError, match="must contain samples"):
        _batch(samples=())


# ---------- 容量与字节限制 ----------


@pytest.mark.parametrize("mode", ["realtime", "reliable"])
@pytest.mark.parametrize(
    "value", [None, True, False, 0, -1, 3.14, "运行中", "", -(2**63), 2**64 - 1]
)
def test_typed_roundtrip(mode: str, value: object) -> None:
    b = _batch(
        mode=mode, samples=(_item(value=value, staleness=500 if mode == "realtime" else None),)
    )
    result = roundtrip(b)
    assert result.sample_time == _AWARE and result.publish_time == _AWARE
    assert result.samples[0].value == value and type(result.samples[0].value) is type(value)
    assert result.samples[0].max_staleness_ms == b.samples[0].max_staleness_ms
    assert route(b) == "wh.hist.batch.farm-a.collector-1.wtg-01.wtg-01"
    assert b"s-0001" not in wire(b) and wire(b) == wire(b)
    with pytest.raises(ValidationError):
        result.mode = mode


@pytest.mark.parametrize(
    "value", [float("nan"), float("inf"), float("-inf"), -(2**63) - 1, 2**64, b"", [], {}]
)
def test_invalid_value(value: object) -> None:
    with pytest.raises(ValueError):
        wire(_batch(samples=(_item(value=value),)))


@pytest.mark.parametrize(
    "offset", [0, 1, 2, 7, 8, 14, 16, 18, 20, 21, 22, 25, 29, 30, 31, -17, -16, -2, -1]
)
def test_changed_payload_rejected(offset: int) -> None:
    b = _batch()
    data = bytearray(wire(b))
    data[offset] ^= 1
    with pytest.raises(ValueError):
        frame.decode(
            route(b), bytes(data), layout(b), mode="reliable", max_samples=500, max_bytes=1048576
        )


@pytest.mark.parametrize(
    "field", ["wind_farm_id", "collector_id", "device_id", "task_id", "device_config_id"]
)
def test_binding_rejects_cross_route(field: str) -> None:
    b = _batch()
    other = b.model_copy(
        update={field: ("dev_" + "d" * 64 if field == "device_config_id" else "other")}
    )
    with pytest.raises(ValueError):
        frame.decode(
            route(other),
            wire(b),
            layout(other),
            mode="realtime",
            max_samples=500,
            max_bytes=1048576,
        )


@pytest.mark.parametrize("count", [1, 500, 501, 1000])
def test_exact_bounds(count: int) -> None:
    b = _batch(samples=tuple(_item(f"p{i:04}", f"s{i}") for i in range(count)))
    data = wire(b)
    assert len(roundtrip(b).samples) == count
    for n, size in [(count - 1, len(data)), (count, len(data) - 1)]:
        with pytest.raises(ValueError):
            frame.encode(b, max_samples=n, max_bytes=size, ttl=500)
        with pytest.raises(ValueError):
            frame.decode(route(b), data, layout(b), mode="reliable", max_samples=n, max_bytes=size)
    with pytest.raises(ValueError):
        frame.encode(b, max_samples=count, max_bytes=len(data), ttl=0)


def test_time_and_shape() -> None:
    with pytest.raises(ValueError):
        _item(sample_time=_AWARE.replace(tzinfo=None))
    assert _item(sample_time=_AWARE.astimezone(timezone(timedelta(hours=8)))).sample_time == _AWARE
    with pytest.raises(ValueError):
        SampleItem.model_validate(
            {"sample_time": _AWARE, "point_id": "p", "sample_id": "s", "quality": "good"}
        )
    with pytest.raises(ValueError):
        SampleItem.model_validate(dict(_item().model_dump(), extra=1))
