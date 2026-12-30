"""按实际启动时间安排生产者与采集者的第一次唤醒。"""

import pytest

from core.application.cadence import first_tick_delay

pytestmark = pytest.mark.unit


def test_independent_starts_observe_same_utc_grid() -> None:
    for start in range(0, 100000000, 100003):
        for period, sampling, offset in [(50000000, False, 0), (100000000, True, 25000000)]:
            delay = first_tick_delay(start, period / 1e9, sampling=sampling)
            assert 0 <= delay < period / 1e9
            assert (start + round(delay * 1e9)) % period == offset


def test_non_integral_rate_keeps_immediate_start() -> None:
    assert first_tick_delay(27123456, 1.0, sampling=True) == 0
    assert first_tick_delay(27123456, 0.07, sampling=True) == 0
