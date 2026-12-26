"""独立频率阶跃、斜坡和恢复，不注入外部功率目标。"""

import pytest

from energy_manager.application.dto.control_input import Mode, ModeAuthorization, Source
from energy_manager.application.services.mode_signals import ModeSignalBank, ModeSignalConfig
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.application.use_cases.internal_targets import (
    InternalModeOptions,
    InternalTargetUseCase,
)
from energy_manager.domain.value_objects.device import Sample

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.parametrize("mode", [Mode.PFR, Mode.INR])
def test_frequency_disturbance(mode):
    inputs = ControlInputManager(
        (ModeAuthorization(mode, True, Source.INTERNAL, 2.0, 2.0),),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes={mode: True},
    )
    bank = ModeSignalBank((ModeSignalConfig(mode, 0.0, 0.0, 0.0, 0.0, 0.0),))
    calibration = (
        {"frequency_hz": 50.0, "gain_kw_per_hz": 1000.0, "deadband_hz": 0.02}
        if mode is Mode.PFR
        else {}
    )
    use = InternalTargetUseCase(
        (InternalModeOptions(mode, 2.0, 2.0, 0.1, 0.04, **calibration),), inputs, bank
    )

    def step(at, hz):
        use.update({"f_meas": Sample(hz, at, "GOOD", 2.0)}, now=at)
        return inputs.available(mode, now=at)

    assert step(1.0, 50.0) is None
    low = step(2.0, 49.8)
    assert low and low.value == pytest.approx(180 if mode is Mode.PFR else -0.2)
    assert step(3.0, 49.6).event_id == low.event_id
    assert step(4.0, 50.0 if mode is Mode.PFR else 49.6) is None
    high = step(5.0, 50.2)
    assert high and high.event_id != low.event_id
    assert high.value == pytest.approx(-180 if mode is Mode.PFR else 0.6)
    if mode is Mode.PFR:
        assert step(6.0, 50.04) is None
        assert step(7.0, 49.9) is not None
        assert step(8.0, 49.96) is None
    assert inputs.available(mode, now=11.0) is None
