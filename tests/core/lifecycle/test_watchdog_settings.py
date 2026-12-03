"""Watchdog 时序参数契约（WatchdogUseCase）。

旧 ``RuntimeSettings`` 默认值契约随该类退役（现行 core.application.settings
仅保留 ADS/日志值类型）；时序参数现由调用方显式传入 ``WatchdogUseCase``
构造函数与 ``configure()``，本文件按现行契约校验时序约束与浮点归一。
"""

from __future__ import annotations

from typing import Any

import pytest

from core.application.protocol_contract import ConnectionHealth
from core.application.watchdog import WatchdogUseCase

TIMING_FIELDS = ("interval", "health_timeout", "connect_timeout")


async def _health() -> ConnectionHealth:
    return ConnectionHealth(True)


async def _noop() -> None:
    return None


def _watchdog(**timing: Any) -> WatchdogUseCase:
    values: dict[str, Any] = {
        "interval": 5.0,
        "health_timeout": 1.0,
        "connect_timeout": 1.0,
    }
    values.update(timing)
    return WatchdogUseCase(health=_health, close=_noop, connect=_noop, **values)


def test_watchdog_timing_accepts_positive_values() -> None:
    watchdog = _watchdog(interval=2, health_timeout=0.25, connect_timeout=3)
    assert watchdog._interval == 2.0
    assert watchdog._health_timeout == 0.25
    assert watchdog._connect_timeout == 3.0


@pytest.mark.parametrize("field", TIMING_FIELDS)
@pytest.mark.parametrize("bad", [0, -0.1])
def test_watchdog_timing_rejects_non_positive(field: str, bad: Any) -> None:
    with pytest.raises(ValueError):
        _watchdog(**{field: bad})


@pytest.mark.parametrize("field", TIMING_FIELDS)
@pytest.mark.parametrize("bad", [0, -0.1])
def test_configure_rejects_non_positive(field: str, bad: Any) -> None:
    watchdog = _watchdog()
    with pytest.raises(ValueError):
        watchdog.configure(
            **{"interval": 5.0, "health_timeout": 1.0, "connect_timeout": 1.0, **{field: bad}}
        )


def test_configure_accepts_positive_values() -> None:
    watchdog = _watchdog()
    watchdog.configure(interval=2, health_timeout=0.25, connect_timeout=3)
    assert watchdog._interval == 2.0
    assert watchdog._health_timeout == 0.25
    assert watchdog._connect_timeout == 3.0


@pytest.mark.parametrize("field", TIMING_FIELDS)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_watchdog_timing_rejects_non_finite(field: str, bad: Any) -> None:
    with pytest.raises(ValueError):
        _watchdog(**{field: bad})


@pytest.mark.parametrize("field", TIMING_FIELDS)
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_configure_rejects_non_finite(field: str, bad: Any) -> None:
    watchdog = _watchdog()
    with pytest.raises(ValueError):
        watchdog.configure(
            **{"interval": 5.0, "health_timeout": 1.0, "connect_timeout": 1.0, **{field: bad}}
        )
