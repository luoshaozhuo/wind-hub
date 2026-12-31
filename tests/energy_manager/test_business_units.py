"""EM 只在边界适配已声明的业务单位。"""

import pytest

from core.infrastructure.redis_reader import RedisStateError
from energy_manager.infrastructure.adapters.outbound.redis_state import RedisPoint
from energy_manager.infrastructure.business_units import business_number

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_control_units_round_trip() -> None:
    point = RedisPoint("farm", "device", "p_meas", "em:p", 1, "kW", "active")
    payload = {
        "data_level": "business",
        "business_point_id": "active",
        "unit": "watt",
        "value": 750000,
    }
    assert point.business_value(payload) == 750
    assert point.business_value(dict(payload, unit="megawatt", value=0.75)) == 750
    assert point.business_value(dict(payload, unit="kilowatt", value=750)) == 750
    assert business_number(750, "kW", "watt") == 750000
    assert business_number(-5, "kvar", "var") == -5000
    with pytest.raises(ValueError):
        business_number(750, "kW", "var")


@pytest.mark.parametrize(
    "change",
    [
        {"data_level": "raw"},
        {"data_level": "protocol"},
        {"data_level": None},
        {"business_point_id": "wrong"},
        {"unit": "kilovar"},
        {"unit": None},
        {"value": True},
    ],
)
def test_reject_nonbusiness_or_mismatched_readings(change: dict[str, object]) -> None:
    point = RedisPoint("farm", "device", "p_meas", "em:p", 1, "kW", "active")
    payload = {
        "data_level": "business",
        "business_point_id": "active",
        "unit": "watt",
        "value": 750000,
    }
    with pytest.raises(RedisStateError):
        point.business_value({**payload, **change})


def test_remote_control_requires_explicit_boolean_binding() -> None:
    name = "device_remote_control_enabled"
    point = RedisPoint("farm", "d", "local_state_rep", "key", 5, "none", name)
    payload = {"data_level": "business", "unit": "none", "business_point_id": name, "value": True}
    assert point.business_value(payload) == "REMOTE"
    assert point.business_value(dict(payload, value=False)) == "LOCAL"
    for value in (0, 1, "REMOTE", "true", None, 1.0):
        with pytest.raises(RedisStateError):
            point.business_value(dict(payload, value=value))
    with pytest.raises(RedisStateError):
        RedisPoint("farm", "d", "local_state_rep", "key", 5, "none").business_value(payload)
    with pytest.raises(RedisStateError):
        point.business_value(dict(payload, business_point_id="device_ready"))
    assert (
        RedisPoint("farm", "d", "is_fault", "key", 5, "none", name).business_value(payload) is True
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("source_time", [None, "2026-12-01T00:00:00Z"])
async def test_optional_source_time_and_required_binding(source_time: str | None) -> None:
    from typing import Any

    from energy_manager.infrastructure.adapters.outbound.redis_state import RedisStateReader

    point = RedisPoint("farm", "", "p_meas", "rt:grid:p", 1, "kW", "active")
    row = {
        "wind_farm_id": "farm",
        "device_id": "grid",
        "point_id": "p",
        "data_level": "business",
        "business_point_id": "active",
        "unit": "watt",
        "value": 750000,
        "quality": "good",
        "sample_time": "2026-12-01T00:00:00Z",
        "source_time": "2026-12-01T00:00:00Z",
        "batch_id": "cycle",
        "sample_id": "cycle.0",
    }

    class Reader(RedisStateReader):
        async def read_points(self, keys: tuple[str, ...]) -> list[dict[str, Any] | None]:
            assert keys == (point.redis_key,)
            return [row.copy()]

    reader = Reader("127.0.0.1:6379", timeout_s=1)
    row["source_time"] = source_time
    sample = (await reader.read((point,)))["", "p_meas"]
    assert (sample.value, sample.source_device, sample.batch_id) == (750, "grid", "cycle")
    assert sample.sample_id == "cycle.0"
    assert sample.device_time == (source_time or "")
    assert reader.nil_count == 0
    row["device_id"] = "other"
    with pytest.raises(RedisStateError, match="invalid Redis sample") as error:
        await reader.read((point,))
    assert str(error.value.__cause__) == "Redis sample identity mismatch"


@pytest.mark.asyncio
async def test_redis_reuses_request_only_for_same_order(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    from core.infrastructure.redis_reader import RedisReader

    async def offline(*args: object) -> None:
        raise ConnectionRefusedError

    monkeypatch.setattr(asyncio, "open_connection", offline)
    reader = RedisReader("localhost:6379", timeout_s=1)
    with pytest.raises(ConnectionRefusedError):
        await reader.mget(("a", "b"))
    first = reader._request
    with pytest.raises(ConnectionRefusedError):
        await reader.mget(("a", "b"))
    assert reader._request is first
    with pytest.raises(RedisStateError):
        await reader.mget(("a", "a"))
    with pytest.raises(ConnectionRefusedError):
        await reader.mget(("b", "a"))
    assert reader._request != first
