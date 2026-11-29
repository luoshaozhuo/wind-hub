"""Delivery STOP/START ownership state machine around settlement timeouts.

_pins the lifecycle contract added for shared physical Gateway targets:

- a settlement timeout must retain ownership (no early physical release);
- a retried STOP after the timeout releases exactly once;
- a START issued while a previous STOP has not settled first completes the
  old cleanup, then re-acquires — never double-releasing or leaking.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from sink_service.application.delivery_definition import DeliveryDefinition
from sink_service.application.realtime import BatchOutcome
from sink_service.application.realtime_delivery import RealtimeDeliveryPort
from sink_service.domain.config import ConfigurationError, ValidatedSnapshot

pytestmark = [pytest.mark.unit, pytest.mark.safety]

_DELIVERY = "dcems_wtg01"
_SINK = "dcems_gateway_01"


def _snapshot(io_wait_timeout_ms: int = 50) -> ValidatedSnapshot:
    """Hand-built snapshot: no config_io, current-contract service runtime."""
    service: dict[str, Any] = {
        "config_sources": {"instances": {"sinks": "demo", "deliveries": "demo"}},
        "runtime": {
            "io_wait_timeout_ms": io_wait_timeout_ms,
            "max_pending_points": 100,
        },
        "metrics": {"metrics_window_ms": 1000},
    }
    documents: dict[str, dict[str, Any]] = {
        "configs/instances/sinks_demo_v1.0.0.yaml": {"sinks": {}},
        "configs/instances/deliveries_demo_v1.0.0.yaml": {"deliveries": {}},
        "configs/templates/deliveries/delivery_realtime_power_v1.0.0.yaml": {
            "schema_version": 1,
            "file_version": "1.0.0",
            "template_id": "realtime_power",
            "delivery_mode": "realtime",
            "source_filter": {},
            "output": {
                "policy": "periodic",
                "period_ms": 50,
                "absolute_threshold": 0.0,
                "relative_threshold": 0.0,
                "data_level": "protocol",
            },
            "staleness": {"max_age_ms": 60000},
        },
        "configs/templates/sinks/sink_gateway_realtime_v1.0.0.yaml": {
            "schema_version": 1,
            "file_version": "1.0.0",
            "template_id": "gateway_realtime",
            "kind": "gateway",
        },
    }
    return ValidatedSnapshot(
        revision="rev-1",
        files=(),
        service=service,
        sinks={
            _SINK: {
                "template_id": "gateway_realtime",
                "template_version": "1.0.0",
                "connection": {"endpoint": "127.0.0.1:52075", "gateway_id": "gw-1"},
            }
        },
        deliveries={
            _DELIVERY: {
                "template_id": "realtime_power",
                "template_version": "1.0.0",
                "sink_id": _SINK,
                "source": {
                    "wind_farm_id": "farm-a",
                    "collector_id": "collector-1",
                    "devices": ["WTG01"],
                    "points": ["fault_status"],
                },
            }
        },
        documents=documents,
    )


class _Writer:
    """Fake native writer: the first settle hangs until cancelled by timeout."""

    def __init__(self) -> None:
        self.settle_calls = 0
        self.io_inflight = False

    async def write_batch(self, samples: tuple[Any, ...]) -> BatchOutcome:
        delivered = tuple(range(len(samples)))
        return BatchOutcome(delivered, delivered)

    async def settle(self) -> BatchOutcome | None:
        self.settle_calls += 1
        if self.settle_calls == 1:
            await asyncio.sleep(30)  # cancelled by wait_for on timeout
        return None


class _Pool:
    def __init__(self) -> None:
        self.acquire_calls = 0
        self.release_calls = 0
        self.writer = _Writer()

    async def acquire(self, sink_id: str, snapshot: ValidatedSnapshot) -> _Writer:
        assert sink_id == _SINK
        self.acquire_calls += 1
        return self.writer

    async def release(self, sink_id: str) -> None:
        assert sink_id == _SINK
        self.release_calls += 1


class _Ingress:
    def __init__(self) -> None:
        self.connected = True
        self.added: list[str] = []
        self.removed: list[str] = []

    async def add(self, delivery_id: str, engine: Any) -> None:
        self.added.append(delivery_id)

    async def remove(self, delivery_id: str) -> None:
        self.removed.append(delivery_id)


def _port() -> tuple[RealtimeDeliveryPort, _Pool, _Ingress]:
    pool = _Pool()
    ingress = _Ingress()
    definition = DeliveryDefinition(
        delivery_id=_DELIVERY, sink_id=_SINK, channel="realtime", desired_state="START"
    )
    port = RealtimeDeliveryPort(definition, _snapshot(), pool, ingress)  # type: ignore[arg-type]
    return port, pool, ingress


async def test_settle_timeout_retains_ownership_without_release() -> None:
    """超时不得提前释放物理连接：release 0 次、所有权保留、状态非假成功。"""
    port, pool, ingress = _port()
    await port.start()
    assert pool.acquire_calls == 1
    assert port.inspect()["delivery"] == "RUNNING"

    with pytest.raises(ConfigurationError, match="settlement timed out"):
        await port.stop()

    assert pool.release_calls == 0, "timeout must not release the physical output"
    assert port._stopping is True
    assert port._engine is not None, "ownership must be retained after timeout"
    assert port._writer is not None
    assert ingress.removed == [_DELIVERY]


async def test_retry_stop_after_timeout_releases_exactly_once() -> None:
    """超时后再次 STOP：完成旧清理，只释放一次，无重复引用计数。"""
    port, pool, _ingress = _port()
    await port.start()
    with pytest.raises(ConfigurationError, match="settlement timed out"):
        await port.stop()

    await asyncio.wait_for(port.stop(), timeout=2)

    assert pool.release_calls == 1, "retry must release exactly once"
    assert port._engine is None
    assert port._writer is None
    assert port._stopping is False
    assert port.inspect()["delivery"] == "STOPPED"

    # 再次 STOP 不得重复释放已清空的所有权。
    await asyncio.wait_for(port.stop(), timeout=2)
    assert pool.release_calls == 1


async def test_start_after_failed_stop_cleans_up_then_restarts() -> None:
    """STOP 失败后的 START 必须先补完旧清理再重建，且各计数平衡。"""
    port, pool, ingress = _port()
    await port.start()
    with pytest.raises(ConfigurationError, match="settlement timed out"):
        await port.stop()

    await asyncio.wait_for(port.start(), timeout=2)

    assert pool.release_calls == 1, "stale ownership must be released before re-acquire"
    assert pool.acquire_calls == 2, "restart re-acquires after cleanup"
    assert ingress.added == [_DELIVERY, _DELIVERY]
    assert port._stopping is False
    assert port.inspect()["delivery"] == "RUNNING"

    await asyncio.wait_for(port.stop(), timeout=2)
    assert pool.release_calls == 2
    assert pool.acquire_calls == 2
    assert port.inspect()["delivery"] == "STOPPED"
