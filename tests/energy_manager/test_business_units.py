"""EM 只在边界适配已声明的业务单位。"""

import pytest

from energy_manager.infrastructure.adapters.outbound.redis_state import RedisPoint, RedisStateError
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
