"""网关滑动窗口只淘汰过期值，不回退累计计数。"""

import pytest

from industrial_gateway.infrastructure import observability

pytestmark = [pytest.mark.module, pytest.mark.functional]


def test_update_and_latency_eviction(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1.0
    monkeypatch.setattr(observability, "monotonic", lambda: now)
    stats = observability.GatewayObservability(window_seconds=10, interval_ms=500)
    stats.record("a", "updated_variables_total", 500)
    stats.latency("a", 10)
    stats.latency("b", 12)
    now = 5.0
    stats.record("a", "updated_variables_total", 300)
    stats.latency("a", 3)
    stats.latency("a", 3)
    now = 11.0
    metrics = {m.name: m.value for m in stats._snapshot()[""]}
    assert metrics["updated_variables_total"] == 800
    assert metrics["updated_variables_rate_per_second"] == 30
    assert metrics["update_latency_ms_p99"] == 3
    now = 15.0
    metrics = {m.name: m.value for m in stats._snapshot()[""]}
    assert "update_latency_ms_p99" not in metrics
    assert metrics["updated_variables_rate_per_second"] == 0
    assert metrics["updated_variables_total"] == 800
