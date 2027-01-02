"""SINK-TC-04 正式测试：运行指标与交付故障诊断（worker 服务状态表面）。

对应 Sink_Service_软件设计_v2_29 §10.2 SINK-TC-04 判据（worker 进程侧）：
无数据不造 0、无 P99 分母不报零、UNKNOWN backlog 不伪装为零、replay 饿死
告警进入状态面、诊断只读且不把 Broker ACK 冒充目标最终消费。Common 九项/
Watch 流（Gap/慢消费/权限撤销）属 Main gRPC 面，仍登记为缺口。
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any

import pytest

from sink_service.application.latency_window import LatencyWindow
from sink_service.application.metrics_snapshot import DeliveryMetricSampler
from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime
from sink_service.infrastructure.worker_process import SinkDataWorker

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _reliable_engine(*, backlog: int | None, connected: bool = True) -> SimpleNamespace:
    return SimpleNamespace(
        received_total=0,
        delivered_total=0,
        failed_total=0,
        write_success_total=0,
        dlq_total=0,
        dlq_invalid_batches_total=0,
        buffer=SimpleNamespace(duplicate_hits=0, identity_conflicts=0, evictions=0),
        filtered_ack_batches_total=0,
        filtered_ack_values_total=0,
        rejected_batches_total=0,
        io_inflight=0,
        _backlog=backlog,
        _client=SimpleNamespace(is_connected=connected),
        latency_window=LatencyWindow(),
    )


def test_metrics_snapshot_omits_unknown_gauges_instead_of_zero() -> None:
    """UNKNOWN backlog/无分母 p99 一律省略，不得填 0（SINK-TC-04 判据）。"""
    sampler = DeliveryMetricSampler(window_ms=60_000)
    sampler.capture({"d0": _reliable_engine(backlog=None)}, reliable=True)
    wire = sampler.snapshot()
    assert "delivery.d0.backlog_messages" not in wire
    assert "delivery.d0.write_latency_ms_p99" not in wire

    sampler.capture({"d0": _reliable_engine(backlog=5, connected=False)}, reliable=True)
    assert (
        "delivery.d0.backlog_messages" not in sampler.snapshot()
    ), "Broker 可见性缺失时 backlog 必须省略而非报 0"

    sampler.capture({"d0": _reliable_engine(backlog=5, connected=True)}, reliable=True)
    wire = sampler.snapshot()
    assert wire["delivery.d0.backlog_messages"]["value"] == 5.0


def test_metrics_snapshot_before_first_capture_is_honestly_not_ready() -> None:
    sampler = DeliveryMetricSampler(window_ms=60_000)
    wire = sampler.snapshot()
    assert set(wire) == {"metrics_snapshot_ready"}
    ready = wire["metrics_snapshot_ready"]
    assert ready["value"] == 0.0
    assert ready["unit"] == "boolean"


def _bare_runtime(*, backlog: int | None, progress_age: float = 0.0) -> Any:
    runtime = object.__new__(CurrentReliableDeliveryRuntime)
    runtime._backlog = backlog
    runtime._reliable = {"replay_starvation_alarm_seconds": 30}
    runtime._writer_error = runtime._snapshot_error = ""
    runtime._capacity_alarm = ""
    runtime._starvation_alarm = ""
    runtime._last_backlog_progress = 0.0
    runtime._definition = SimpleNamespace(delivery_id="delivery-rel")
    runtime._progress_now = progress_age
    return runtime


def test_replay_starvation_alarm_latches_once_and_clears_on_progress(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """持续积压且无 ACK 进展 → 告警；进展恢复 → 清除；日志只发一次。"""
    runtime = _bare_runtime(backlog=3)
    with caplog.at_level(logging.WARNING):
        runtime._check_replay_starvation(60.0)  # 进展停在 0.0，阈值 30s
        assert runtime._starvation_alarm.startswith("REPLAY_STARVATION")
        runtime._check_replay_starvation(120.0)
        runtime._check_replay_starvation(180.0)
    warnings = [r for r in caplog.records if "replay backlog" in r.getMessage()]
    assert len(warnings) == 1, "锁存告警期间不得形成日志风暴"

    runtime._last_backlog_progress = 200.0
    runtime._check_replay_starvation(210.0)
    assert runtime._starvation_alarm == ""


def test_unknown_backlog_never_triggers_starvation_alarm() -> None:
    """backlog 量表 UNKNOWN 时不得按零处理，也不得误报饿死。"""
    runtime = _bare_runtime(backlog=None)
    runtime._check_replay_starvation(10_000.0)
    assert runtime._starvation_alarm == ""


def _bare_worker(runtime: Any) -> SinkDataWorker:
    worker = object.__new__(SinkDataWorker)
    worker.plan = SimpleNamespace(
        deliveries=[
            SimpleNamespace(
                delivery_id="delivery-rel", mode="reliable", enabled=True, sink_id="kafka-main"
            )
        ],
        config_hash="a" * 64,
    )
    worker.role = "reliable"
    worker._realtime = None
    worker._reliable = {"delivery-rel": runtime}
    worker._reliable_quota = None
    worker._shutdown_failed = False
    worker._started = True
    worker._stopped = set()
    return worker


def test_starvation_alarm_surfaces_as_degraded_in_status() -> None:
    runtime = _bare_runtime(backlog=3)
    runtime._check_replay_starvation(60.0)
    runtime.last_error = ""
    runtime._task = SimpleNamespace(done=lambda: False)
    worker = _bare_worker(runtime)
    assert worker.state("delivery-rel") == "DEGRADED"
    status = worker.status()
    assert status["deliveries"]["delivery-rel"]["error"].startswith("REPLAY_STARVATION")


def test_diagnose_is_read_only_and_labels_unproven_target_not_run() -> None:
    """诊断只读：零写入调用；Kafka ACK≠目标最终消费，未证部分如实 NOT_RUN。"""
    writes: list[str] = []

    class _QuietClient:
        is_connected = True

    runtime = _bare_runtime(backlog=None)
    runtime._client = _QuietClient()
    runtime._subscription = object()
    runtime._adapter = SimpleNamespace(
        write_batch=lambda *_a, **_k: writes.append("write"),
        close=lambda: writes.append("close"),
    )
    worker = _bare_worker(runtime)
    details = worker.diagnose("delivery-rel")
    assert writes == [], "诊断不得触发任何业务写入"
    assert details["source_jetstream.delivery-rel"]["status"] == "PASS"
    assert details["target.delivery-rel"]["status"] == "NOT_RUN"
    assert "actual business I/O" in details["target.delivery-rel"]["detail"]


def test_history_retention_risk_is_visible_in_worker_status() -> None:
    runtime = _bare_runtime(backlog=50)
    runtime.last_error = ""
    runtime._task = SimpleNamespace(done=lambda: False)
    runtime._capacity_alarm = "SOURCE_RETENTION_RISK: first=100 ack_floor=30"
    status = _bare_worker(runtime).status()["deliveries"]["delivery-rel"]
    assert status == {"state": "DEGRADED", "error": runtime._capacity_alarm}
