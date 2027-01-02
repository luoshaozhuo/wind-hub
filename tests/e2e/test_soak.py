"""D10 real three-exit soak: continuous producer, independent feedback, RSS/CPU/lag.

No direct publication to Kafka or Redis is permitted. A single DG generation
remains active for the entire approved test duration.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts.ordered_values import micros
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.resources import docker_resources
from tests.e2e.test_capacity import (
    _latency,
    _stats,
    _verify_actual_fleet,
)
from tests.e2e.test_full_chain_fault import _one_source_at_every_exit
from tests.e2e.test_three_exit import _dcems, _matching, _RedisWindow, _storage, _tdengine, _truth

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


_COUNTERS = (
    "persisted_points",
    "persisted_rows",
    "confirmed_records",
    "write_unknown",
    "schema_conflicts",
)


def _metrics(service: dict[str, Any], *, storage: bool = False) -> dict[str, Any]:
    """使用服务默认窗口，保留原始数值和服务端实际返回的采样信息。"""
    metadata = (("authorization", f"Bearer {require_token(service['token_env'])}"),)
    with grpc.insecure_channel(service["endpoint"]) as channel:
        stub = common_rpc.CommonServiceStub(channel)
        if storage:
            identity = stub.GetServiceInfo(common.Empty(), metadata=metadata, timeout=10)
            assert identity.runtime_instance_id
        response = stub.GetMetrics(common.GetMetricsRequest(), metadata=metadata, timeout=10)
        observed = time.monotonic()
        sample: dict[str, Any] = {
            "metrics": {m.name: m.value for m in response.metrics},
            "metric_details": {
                m.name: {
                    "unit": m.unit,
                    "window_ms": m.window_ms,
                    "sampled_at": m.sampled_at.ToJsonString() if m.HasField("sampled_at") else None,
                }
                for m in response.metrics
            },
        }
        if storage:
            assert set(_COUNTERS) | {"buffer_rows", "buffer_bytes"} <= sample["metrics"].keys()
            assert all(
                m.unit and not m.window_ms and m.HasField("sampled_at") for m in response.metrics
            )
            info = stub.GetServiceInfo(common.Empty(), metadata=metadata, timeout=10)
            assert (
                info.runtime_instance_id == identity.runtime_instance_id
            ), "Storage restarted during sample"
            sample.update(instance=info.runtime_instance_id, monotonic_s=observed)
        return sample


def _interval(previous: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """实例切换或累计量回退时保留原始快照，不推算速率。"""
    if previous["instance"] != current["instance"]:
        return {"error": "Storage instance changed"}
    elapsed = current["monotonic_s"] - previous["monotonic_s"]
    if elapsed <= 0:
        return {"error": "invalid sample interval"}
    delta = {key: current["metrics"][key] - previous["metrics"][key] for key in _COUNTERS}
    if any(value < 0 for value in delta.values()):
        return {"error": "Storage counter decreased"}
    return {
        "seconds": elapsed,
        "delta": delta,
        "per_second": {key: value / elapsed for key, value in delta.items()},
    }


def _history_progress(
    manifest: dict[str, Any],
    pending: list[tuple[dict[str, Any], dict[str, Any]]],
    beginning: datetime,
) -> None:
    """对固定的实时源逐出口核实。已经命中的证据不随滚动查询淘汰。"""
    if not pending:
        return
    tolerance = manifest["tolerance"]
    seconds = float(tolerance["seconds"])
    margin = timedelta(seconds=seconds)
    left = max(beginning, min(source["time"] for source, _ in pending) - margin)
    right = max(source["time"] for source, _ in pending) + margin + timedelta(microseconds=1)
    td = manifest["tdengine"]
    # 自动供给的滚动 2048 行可能淘汰尚在等待的旧锚点。
    sql = td["sql"]
    suffix = " ORDER BY ts DESC LIMIT 2048"
    if sql.endswith(suffix) and " WHERE " in sql:
        td = {
            **td,
            "sql": sql.removesuffix(suffix)
            + f" AND ts >= {micros(left)} AND ts < {micros(right)} ORDER BY ts",
        }
    rows = {
        "tdengine": _tdengine(td, since=left),
        "storage_rpc": _storage(manifest["storage"], left, right),
    }
    unresolved = []
    for source, record in pending:
        for name, samples in rows.items():
            if name in record["history"]:
                continue
            for row in samples:
                if _matching(
                    [source], [row], seconds=seconds, relative=float(tolerance["value_relative"])
                ):
                    record["history"][name] = row["time"].isoformat()
                    break
        if len(record["history"]) != 2:
            unresolved.append((source, record))
    pending[:] = unresolved


def test_real_30_device_ten_hz_soak_with_all_outlets_and_resource_bounds(
    live_e2e: dict[str, Any], evidence_dir: Path
) -> None:
    manifest = live_e2e
    settings = manifest["soak"]
    assert settings["device_count"] == 30
    assert settings["point_count_per_device"] == 500
    assert settings["sample_hz"] == 10
    duration = int(settings["duration_s"])
    interval = int(settings["observe_interval_s"])
    assert duration >= 600 and 5 <= interval <= 60
    assert duration >= 4 * interval
    assert 0 < settings["drain_timeout_s"] <= 120
    source = manifest["generator"]
    monitored = settings["monitored_services"]
    assert isinstance(monitored, list) and {
        "collector",
        "sink",
        "storage",
        "gateway_g2",
    } <= set(monitored)

    if settings["resource_bounds"]:
        assert set(settings["resource_bounds"]) == set(monitored)

    containers: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for name in monitored:
        entry = manifest["gateway_g2"] if name == "gateway_g2" else manifest["services"][name]
        container = entry["container"]
        project = manifest["business_project"]
        docker_inspect(container, project)
        containers[name] = (container, project, entry)
    for group in ("nats", "kafka", "redis", "tdengine"):
        docker_inspect(
            manifest[group]["container"],
            manifest["infrastructure_project"],
        )
    docker_inspect(
        manifest["dcems"]["db_container"],
        manifest["dcems"]["compose_project"],
    )

    storage_endpoint = containers["storage"][2]
    initial = previous = _metrics(storage_endpoint, storage=True)
    before = _stats(manifest["storage"])
    assert not before.replay_in_progress
    metadata = (("authorization", f"Bearer {require_token(source['token_env'])}"),)
    measurements: list[dict[str, Any]] = []
    pending: list[tuple[dict[str, Any], dict[str, Any]]] = []
    beginning = datetime.now(UTC)
    with grpc.insecure_channel(source["endpoint"]) as channel:
        generator = dg_rpc.DataGeneratorServiceStub(channel)
        started = generator.StartGeneration(
            dg.StartGenerationRequest(scenario_id=settings["scenario_id"]),
            metadata=metadata,
            timeout=20,
        )
        assert started.accepted and started.generation_id
        try:
            actual_devices = _verify_actual_fleet(
                generator,
                settings["scenario_id"],
                30,
                500,
                metadata,
                started.generation_id,
            )
            start = time.monotonic()
            next_read = start + interval
            while time.monotonic() - start < duration:
                time.sleep(max(0, next_read - time.monotonic()))
                next_read += interval
                observed_at = datetime.now(UTC)
                previous_time = max(beginning, observed_at - timedelta(seconds=interval + 2))
                # 先固定短 TTL 实时读数，再读取同代源记录，避免用旧快照配新读数。
                realtime = _RedisWindow(previous_time).observe(manifest["redis"])
                truth = [
                    item
                    for item in _truth(source, started.generation_id, beginning)
                    if item["time"] >= previous_time
                ]
                outlets = {
                    "redis": realtime,
                    "dcems": _dcems(manifest["dcems"], since=previous_time),
                }
                matched = _one_source_at_every_exit(truth, outlets, manifest["tolerance"])
                assert matched is not None, (
                    "no common DG source for fresh DCEMS and Redis observations",
                    observed_at,
                    len(truth),
                    {k: len(v) for k, v in outlets.items()},
                )
                counters = _stats(manifest["storage"])
                assert not counters.replay_in_progress
                assert not any(p.block_reason for p in counters.partitions)
                resources: dict[str, dict[str, Any]] = {}
                for role, (container, project, endpoint) in containers.items():
                    cpu, rss_mib = docker_resources(container, project)
                    resources[role] = {
                        "cpu_percent": cpu,
                        "rss_mib": rss_mib,
                        **_metrics(endpoint, storage=role == "storage"),
                    }
                    if role == "storage":
                        resources[role]["interval"] = _interval(previous, resources[role])
                        previous = resources[role]
                    if settings["resource_bounds"]:
                        limit = settings["resource_bounds"][role]
                        assert cpu <= float(limit["max_cpu_percent"]), (role, cpu)
                        assert rss_mib <= float(limit["max_rss_mib"]), (role, rss_mib)
                measurements.append(
                    {
                        "elapsed_s": time.monotonic() - start,
                        "observed_at": observed_at.isoformat(),
                        "history": {},
                        "source_time": matched["time"].isoformat(),
                        "source_device": matched["device_id"],
                        "source_point": matched["point_id"],
                        "source_value": matched["value"],
                        "outlet_counts": {name: len(items) for name, items in outlets.items()},
                        "storage_persisted_total": counters.persisted_points_total,
                        "storage_buffer_rows": counters.buffer_rows,
                        "storage_partitions_lag": sum(p.lag for p in counters.partitions),
                        "resources": resources,
                    }
                )
                pending.append((matched, measurements[-1]))
                _history_progress(manifest, pending, beginning)
        finally:
            stopped = generator.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=metadata,
                timeout=20,
            )
            assert stopped.accepted

    # 使用当前场景既有排空预算，保留未闭合的窗口供逐项复核。
    deadline = time.monotonic() + settings["drain_timeout_s"]
    while pending and time.monotonic() < deadline:
        _history_progress(manifest, pending, beginning)
        if pending:
            time.sleep(1)
    after = _stats(manifest["storage"])
    assert len(measurements) >= duration // interval - 1
    final = _metrics(storage_endpoint, storage=True)
    final["interval"] = _interval(previous, final)
    errors = [
        item["interval"]["error"]
        for item in [*(m["resources"]["storage"] for m in measurements), final]
        if "error" in item["interval"]
    ]
    persisted = None if errors else after.persisted_points_total - before.persisted_points_total
    lag = [float(m["storage_partitions_lag"]) for m in measurements]
    (evidence_dir / "d10-soak-30x500x10hz.json").write_text(
        json.dumps(
            {
                "duration_s": duration,
                "generation_id": started.generation_id,
                "verified_dg_device_ids": actual_devices,
                "source": "real Data Generator",
                "nominal_points_per_s": 150000,
                "storage_initial": initial,
                "storage_final": final,
                "storage_discontinuities": errors,
                "storage_persisted_delta": persisted,
                "observations": len(measurements),
                "lag_p50": _latency(lag, 0.50),
                "lag_p95": _latency(lag, 0.95),
                "lag_p99": _latency(lag, 0.99),
                "samples": measurements,
                "history_pending": len(pending),
                "resource_limits_supplied": bool(settings["resource_bounds"]),
                "kafka_ack_as_persistence": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    assert not errors and persisted is not None, errors
    assert not pending, "unresolved historical evidence for fixed DG sources"
    assert not after.replay_in_progress
    if settings["min_persisted_fraction"] is not None:
        assert persisted >= float(settings["min_persisted_fraction"]) * (30 * 500 * 10 * duration)
    if settings["max_partition_lag"] is not None:
        assert all(
            item["storage_partitions_lag"] <= settings["max_partition_lag"] for item in measurements
        )
    if (
        not settings["resource_bounds"]
        or settings["min_persisted_fraction"] is None
        or settings["max_partition_lag"] is None
    ):
        pytest.fail(
            "BLOCKED: soak measured, acceptance limits pending qualification", pytrace=False
        )
