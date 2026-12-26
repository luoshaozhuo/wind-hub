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
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.resources import docker_resources
from tests.e2e.test_capacity import (
    _latency,
    _stats,
    _verify_actual_fleet,
)
from tests.e2e.test_full_chain_fault import (
    _one_source_at_every_exit,
    _outlets,
)
from tests.e2e.test_three_exit import _RedisWindow, _truth

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _metrics(service: dict[str, Any]) -> dict[str, float]:
    metadata = (("authorization", f"Bearer {require_token(service['token_env'])}"),)
    with grpc.insecure_channel(service["endpoint"]) as channel:
        response = common_rpc.CommonServiceStub(channel).GetMetrics(
            common.GetMetricsRequest(window_ms=60000),
            metadata=metadata,
            timeout=10,
        )
    return {metric.name: metric.value for metric in response.metrics}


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
    source = manifest["generator"]
    monitored = settings["monitored_services"]
    assert isinstance(monitored, list) and {
        "collector",
        "sink",
        "storage",
        "gateway_g2",
    } <= set(monitored)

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

    before = _stats(manifest["storage"])
    assert not before.replay_in_progress
    metadata = (("authorization", f"Bearer {require_token(source['token_env'])}"),)
    measurements: list[dict[str, Any]] = []
    beginning = datetime.now(UTC)
    with grpc.insecure_channel(source["endpoint"]) as channel:
        generator = dg_rpc.DataGeneratorServiceStub(channel)
        started = generator.StartGeneration(
            dg.StartGenerationRequest(scenario_id=settings["scenario_id"]),
            metadata=metadata,
            timeout=20,
        )
        assert started.accepted and started.generation_id
        actual_devices = _verify_actual_fleet(
            generator,
            settings["scenario_id"],
            30,
            500,
            metadata,
            started.generation_id,
        )
        start = time.monotonic()
        try:
            next_read = start + interval
            while time.monotonic() - start < duration:
                time.sleep(max(0, next_read - time.monotonic()))
                next_read += interval
                observed_at = datetime.now(UTC)
                previous_time = observed_at - timedelta(seconds=interval + 2)
                truth = [
                    item
                    for item in _truth(source, started.generation_id, beginning)
                    if item["time"] >= previous_time
                ]
                outlets = _outlets(
                    manifest,
                    previous_time,
                    observed_at + timedelta(seconds=10),
                    _RedisWindow(previous_time),
                )
                matched = _one_source_at_every_exit(
                    truth,
                    outlets,
                    manifest["tolerance"],
                )
                assert matched is not None, (
                    "three-exit soak lost fresh simultaneous DCEMS Redis TDengine "
                    "and formal Storage RPC evidence"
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
                        "metrics": _metrics(endpoint),
                    }
                    if settings["resource_bounds"]:
                        limit = settings["resource_bounds"][role]
                        assert cpu <= float(limit["max_cpu_percent"]), (role, cpu)
                        assert rss_mib <= float(limit["max_rss_mib"]), (role, rss_mib)
                measurements.append(
                    {
                        "elapsed_s": time.monotonic() - start,
                        "observed_at": observed_at.isoformat(),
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
        finally:
            stopped = generator.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=metadata,
                timeout=20,
            )
            assert stopped.accepted

    after = _stats(manifest["storage"])
    assert len(measurements) >= duration // interval - 1
    persisted = after.persisted_points_total - before.persisted_points_total
    lag = [float(m["storage_partitions_lag"]) for m in measurements]
    (evidence_dir / "d10-soak-30x500x10hz.json").write_text(
        json.dumps(
            {
                "duration_s": duration,
                "generation_id": started.generation_id,
                "verified_dg_device_ids": actual_devices,
                "source": "real Data Generator",
                "nominal_points_per_s": 150000,
                "storage_persisted_delta": persisted,
                "observations": len(measurements),
                "lag_p50": _latency(lag, 0.50),
                "lag_p95": _latency(lag, 0.95),
                "lag_p99": _latency(lag, 0.99),
                "samples": measurements,
                "kafka_ack_as_persistence": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    if (
        not settings["resource_bounds"]
        or settings["min_persisted_fraction"] is None
        or settings["max_partition_lag"] is None
    ):
        pytest.fail(
            "BLOCKED: soak measured, acceptance limits pending qualification", pytrace=False
        )
    assert persisted >= float(settings["min_persisted_fraction"]) * (30 * 500 * 10 * duration)
    assert not after.replay_in_progress
    assert all(
        item["storage_partitions_lag"] <= settings["max_partition_lag"] for item in measurements
    )
