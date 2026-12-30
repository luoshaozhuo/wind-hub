"""采集启动相位与其他周期的隔离。"""

import pytest

pytestmark = pytest.mark.unit


def test_first_sample_phase_leaves_model_publish_time_without_changing_period() -> None:
    from core.application.cadence import first_tick_delay

    assert first_tick_delay(0, 0.1, sampling=True) == 0.025
    assert first_tick_delay(25_000_000, 0.1, sampling=True) == 0
    assert first_tick_delay(26_000_000, 0.1, sampling=True) == 0.099
    assert first_tick_delay(0, 0.05, sampling=True) == 0.005
    assert first_tick_delay(0, 0.2, sampling=True) == 0
    assert first_tick_delay(0, 0.05, sampling=False) == 0
