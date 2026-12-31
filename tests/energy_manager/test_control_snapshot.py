"""控制槽快照、测点缺失和重复反馈的定向回归。"""

import json
from unittest.mock import AsyncMock

import pytest

from energy_manager.application.dto.control_input import Mode, ModeAuthorization, Source
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.application.use_cases.control_targets import ControlTargetsUseCase, TargetRoute
from energy_manager.domain.services.control_law import (
    ControllerParameters,
    ControllerSample,
    Law,
    StatefulController,
)
from energy_manager.domain.services.fixed_slots import FixedSlotClock
from energy_manager.domain.value_objects.device import Sample
from energy_manager.infrastructure.adapters.outbound.redis_state import RedisPoint, RedisStateReader

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.mark.parametrize("law", list(Law))
def test_new_reference_does_not_integrate_one_feedback_twice(law: Law) -> None:
    controller = StatefulController(law, ControllerParameters(kp=1, ki=1, kd=1))
    controller.update(ControllerSample(10, 2, 1))
    first = controller.update(ControllerSample(10, 3, 2))
    second = controller.update(ControllerSample(15, 3, 2))
    assert second.value == first.value + 5
    assert second.derivative == first.derivative
    assert second.integral == first.integral
    third = controller.update(ControllerSample(15, 4, 3))
    if law in (Law.PI, Law.PID):
        assert third.integral == first.integral + 11


def test_result_wakeup_cannot_open_second_read() -> None:
    clock = FixedSlotClock(anchor=0, period=0.2)
    assert clock.pending_deadline(0.01) == 0.2
    assert clock.claim(now=0.01, busy=False)
    assert clock.pending_deadline(0.02) is None
    assert clock.pending_deadline(0.201) == 0.4


@pytest.mark.parametrize("missing", [True, False])
def test_recovery_cannot_replay_manual_interval(missing: bool) -> None:
    mode = Mode.AGC
    manager = ControlInputManager(
        (ModeAuthorization(mode, True, Source.REDIS, 1, 1),),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes={mode: True},
    )
    targets = ControlTargetsUseCase(
        manager, (TargetRoute(mode, Source.REDIS, "absolute", "p_agc", 1),), frozenset()
    )
    values = {("", "p_agc"): Sample(100.0, 1.0, "GOOD", 1.0)}
    targets.accept_redis(values, now=1.1)
    assert manager.selected("p", now=1.1)
    if missing:
        targets.accept_redis({}, now=1.2)
    else:
        targets.set_mode_enabled(mode, False, ready=True)
        targets.set_mode_enabled(mode, True, ready=True)
    assert manager.selected("p", now=1.2) is None
    targets.accept_redis(values, now=1.3)
    assert (manager.selected("p", now=1.3) is not None) == missing


@pytest.mark.asyncio
@pytest.mark.parametrize("quality", ["good", "bad", "not_collected", "absent"])
async def test_unavailable_point_does_not_drop_other_devices(quality: str) -> None:
    reader = RedisStateReader("localhost:6379", timeout_s=1)
    bindings = tuple(RedisPoint("f", d, "p_meas", f"f:{d}:p", 1, "kW") for d in ("a", "b"))

    def item(device: str, status: str, value: float | None) -> bytes:
        return json.dumps(
            {
                "wind_farm_id": "f",
                "device_id": device,
                "point_id": "p",
                "unit": "kW",
                "business_point_id": "power",
                "data_level": "business",
                "value": value,
                "quality": status,
                "sample_time": "2026-12-29T00:00:00Z",
            }
        ).encode()

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            reader,
            "mget",
            AsyncMock(
                return_value=[
                    item("a", "good", 12.0),
                    None if quality == "absent" else item("b", quality, None),
                ]
            ),
        )
        result = await reader.read(bindings)
    assert set(result) == {("a", "p_meas")}
    assert result["a", "p_meas"].value == 12
    sample = result["a", "p_meas"]
    assert sample.valid_at(sample.source_timestamp + 0.49)
    assert not sample.valid_at(sample.source_timestamp + 0.50)
    assert not sample.valid_at(sample.source_timestamp + 0.52)


@pytest.mark.parametrize(("age", "validity"), [(1.0, 1.0), (0.75, 0.5), (1.01, 1.0)])
def test_expired_station_target_does_not_discard_other_axis(age: float, validity: float) -> None:
    """目标到期仅撤销对应模式，正常轴保持可用，新批次恢复。"""
    modes = (Mode.AGC, Mode.AVC)
    inputs = ControlInputManager(
        tuple(ModeAuthorization(m, True, Source.REDIS, 1, 1) for m in modes),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes=dict.fromkeys(modes, True),
    )
    targets = ControlTargetsUseCase(
        inputs,
        (
            TargetRoute(Mode.AGC, Source.REDIS, "absolute", "p_agc", validity),
            TargetRoute(Mode.AVC, Source.REDIS, "reactive", "q_avc", 1),
        ),
        frozenset({"D"}),
    )
    readings = {
        ("", "p_agc"): Sample(250.0, 10 - age, "GOOD", 1),
        ("", "q_avc"): Sample(-4.0, 9.875, "GOOD", 1),
    }
    targets.accept_redis(readings, now=10)
    assert inputs.available(Mode.AGC, now=10) is None
    assert inputs.available(Mode.AVC, now=10) is not None
    readings["", "p_agc"] = Sample(251.0, 10.125, "GOOD", 1)
    targets.accept_redis(readings, now=10.25)
    assert inputs.available(Mode.AGC, now=10.25) is not None
    assert inputs.available(Mode.AVC, now=10.25) is not None
