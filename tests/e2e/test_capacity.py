"""Storage capacity evidence from the full, simultaneously active live stack.

This test does not publish synthetic Kafka rows. Only actual Generator →
Gateway → Collector → NATS → Sink → Kafka → Storage → TDengine data counts.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import data_generator_pb2 as generator
from contracts import data_generator_pb2_grpc as generator_rpc
from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as storage_rpc
from contracts.ordered_values import micros
from tests.e2e.capacity_coverage import coverage, wait_upstream, watermark
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.resources import docker_resources
from tests.e2e.test_three_exit import _dcems, _redis, _tdengine

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.performance,
    pytest.mark.real_service,
    pytest.mark.e2e,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _latency(values: list[float], quantile: float) -> float:
    assert values
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * quantile)))
    return ordered[index]


def _stats(config: dict[str, Any]) -> storage.GetStorageStatsResponse:
    token = require_token(config["token_env"])
    with grpc.insecure_channel(config["endpoint"]) as channel:
        return storage_rpc.StorageServiceStub(channel).GetStorageStats(
            storage.GetStorageStatsRequest(wind_farm_id=config["wind_farm_id"]),
            metadata=(("authorization", f"Bearer {token}"),),
            timeout=20,
        )


def _verify_actual_fleet(
    client: generator_rpc.DataGeneratorServiceStub,
    scenario_id: str,
    expected_devices: int,
    expected_points: int,
    metadata: tuple[tuple[str, str], ...],
    generation_id: str,
) -> list[str]:
    """Measure the real configured DG fleet; manifest declarations are not proof."""
    cursor = ""
    seen: set[str] = set()
    device_ids: list[str] | None = None
    for _ in range(100):
        page = client.ListScenarios(
            generator.ListScenariosRequest(page_size=100, page_token=cursor),
            metadata=metadata,
            timeout=20,
        )
        for scenario in page.scenarios:
            if scenario.scenario_id == scenario_id:
                assert device_ids is None, "duplicate actual scenario ID"
                device_ids = list(scenario.device_ids)
        if not page.next_page_token:
            break
        assert page.next_page_token not in seen
        seen.add(page.next_page_token)
        cursor = page.next_page_token
    else:
        raise AssertionError("DG scenario pagination did not terminate")
    assert device_ids is not None, f"DG has no actual scenario {scenario_id}"
    assert (
        len(set(device_ids)) == len(device_ids) == expected_devices
    ), "actual DG device count differs from capacity scenario"

    def check_one(device_id: str) -> None:
        # DG 每页最多 500 条，还会返回模型天气输入。它们不是采集点。
        from data_generator.domain.services.inputs import PV_STIMULI, WEATHER_INPUTS

        points: set[str] = set()
        weather: set[str] = set()
        tokens: set[str] = set()
        cursor = ""
        version = ""
        for _ in range(100):
            page = client.ListVariables(
                generator.ListVariablesRequest(
                    generation_id=generation_id,
                    device_id=device_id,
                    page_size=500,
                    page_token=cursor,
                ),
                metadata=metadata,
                timeout=20,
            )
            assert page.point_table_version and page.generation_state == "RUNNING"
            version = version or page.point_table_version
            assert version == page.point_table_version
            for point in page.variables:
                key = point.point_id
                assert key and key not in points and key not in weather
                if point.source == "WEATHER_INPUT":
                    assert point.role == "INPUT" and (key in WEATHER_INPUTS or key in PV_STIMULI)
                    weather.add(key)
                else:
                    assert point.source == "POINT_TABLE", point.source
                    points.add(key)
            cursor = page.next_page_token
            if not cursor:
                break
            assert page.variables and cursor not in tokens
            tokens.add(cursor)
        else:
            raise AssertionError("DG variable pagination did not terminate")
        assert len(points) == expected_points, (device_id, len(points))

    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(check_one, device_ids))
    return device_ids


@pytest.mark.parametrize("live_e2e", [30, 100, 300], indirect=True, scope="module")
def test_capacity_scenario_against_independent_persisted_points(
    live_e2e: dict[str, Any], evidence_dir: Path
) -> None:
    config = live_e2e
    device_count = config["selected_count"]
    scenario = config["capacity"][str(device_count)]
    assert scenario["device_count"] == device_count
    assert scenario["point_count_per_device"] == 500
    assert scenario["sample_hz"] == 10
    seconds = scenario["duration_s"]
    assert isinstance(seconds, int) and seconds >= 60
    project = config["business_project"]
    for name in ("generator", "storage"):
        docker_inspect(config[name]["container"], project)
    for name in ("nats", "kafka", "redis", "tdengine"):
        docker_inspect(config[name]["container"], config["infrastructure_project"])
    docker_inspect(config["dcems"]["db_container"], config["dcems"]["compose_project"])

    before = _stats(config["storage"])
    assert before.service_state in {"READY", "DEGRADED"} and not before.replay_in_progress
    start = time.monotonic()
    generator_config = config["generator"]
    metadata = (("authorization", f"Bearer {require_token(generator_config['token_env'])}"),)
    progress: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    resources: list[dict[str, Any]] = []
    monitored = {
        "generator": (config["generator"]["container"], project),
        "storage": (config["storage"]["container"], project),
        "gateway_g1": (config["gateway_g1"]["container"], project),
        "gateway_g2": (config["gateway_g2"]["container"], project),
        "collector": (
            config["services"]["collector"]["container"],
            project,
        ),
        "sink": (config["services"]["sink"]["container"], project),
        **{
            name: (config[name]["container"], config["infrastructure_project"])
            for name in ("nats", "kafka", "redis", "tdengine")
        },
        "dcems-server": (
            config["dcems"]["server_container"],
            config["dcems"]["compose_project"],
        ),
    }
    if scenario["resource_bounds"]:
        assert set(monitored) == set(scenario["resource_bounds"])
    with grpc.insecure_channel(generator_config["endpoint"]) as channel:
        client = generator_rpc.DataGeneratorServiceStub(channel)
        response = client.StartGeneration(
            generator.StartGenerationRequest(scenario_id=scenario["scenario_id"]),
            metadata=metadata,
            timeout=25,
        )
        assert response.accepted and response.generation_id, response
        try:
            actual_devices = _verify_actual_fleet(
                client,
                scenario["scenario_id"],
                device_count,
                500,
                metadata,
                response.generation_id,
            )
            first = asyncio.run(watermark(config["nats"])) if device_count <= 100 else 0
            window_start = datetime.now(UTC)
            start = time.monotonic()
            next_sample = start + 1
            while time.monotonic() - start < seconds:
                time.sleep(max(0, next_sample - time.monotonic()))
                next_sample += 1
                observed_at = time.monotonic()
                point = _stats(config["storage"])
                latencies_ms.append((time.monotonic() - observed_at) * 1000)
                if len(progress) % 15 == 0:
                    snapshot: dict[str, Any] = {
                        "elapsed_s": time.monotonic() - start,
                        "services": {},
                    }
                    for name, (container, owner) in monitored.items():
                        cpu, rss = docker_resources(container, owner)
                        snapshot["services"][name] = {
                            "cpu_percent": cpu,
                            "rss_mib": rss,
                        }
                        if device_count <= 100 and scenario["resource_bounds"]:
                            bounds = scenario["resource_bounds"][name]
                            assert cpu <= float(bounds["max_cpu_percent"])
                            assert rss <= float(bounds["max_rss_mib"])
                    resources.append(snapshot)
                progress.append(
                    {
                        "elapsed_s": time.monotonic() - start,
                        "persisted_points": point.persisted_points_total,
                        "persisted_rows": point.persisted_rows_total,
                        "buffer_rows": point.buffer_rows,
                        "lag": sum(item.lag for item in point.partitions),
                        "blocked": [
                            f"{item.topic}/{item.partition}:{item.block_reason}"
                            for item in point.partitions
                            if item.block_reason
                        ],
                        "replay": point.replay_in_progress,
                    }
                )
            # 给各相位至少两个窗后采集周期形成可靠水位，不移动计分窗口。
            time.sleep(max(0, start + seconds + 0.2 - time.monotonic()))
            # All three outputs still have to be live during the load.
            # 同一时段并发取三个出口，保留每个出口的失败信息及末样本时标。
            outlets: dict[str, Callable[..., list[dict[str, Any]]]] = {
                "redis": _redis,
                "tdengine": _tdengine,
                "dcems": _dcems,
            }
            report: dict[str, Any] = {}
            with ThreadPoolExecutor(max_workers=3) as pool:
                futures = {
                    k: pool.submit(reader, config[k], since=window_start)
                    for k, reader in outlets.items()
                }
                for key, future in futures.items():
                    try:
                        rows = future.result()
                        report[key] = {
                            "count": len(rows),
                            "last": max((r["time"] for r in rows), default=None),
                        }
                    except Exception as exc:
                        report[key] = {"count": 0, "error_type": type(exc).__name__}
            (evidence_dir / f"capacity-{device_count}-outlets.json").write_text(
                json.dumps(report, default=str), encoding="utf-8"
            )
            assert all(
                item["count"] and item["last"] >= window_start for item in report.values()
            ), report
        finally:
            stopped = client.StopGeneration(
                generator.StopGenerationRequest(generation_id=response.generation_id),
                metadata=metadata,
                timeout=25,
            )
            assert stopped.accepted

    # Allow bounded Storage drain; measure final durable rows, never infer
    # persistence solely from Kafka send completion or ack counters.
    deadline = time.monotonic() + scenario["drain_timeout_s"]
    upstream = True
    if device_count <= 100:
        upstream = asyncio.run(
            wait_upstream(
                config,
                actual_devices,
                micros(window_start) + seconds * 1_000_000,
                deadline,
                evidence_dir / f"capacity-{device_count}-upstream.jsonl",
            )
        )
    after = _stats(config["storage"])
    while (
        after.buffer_rows or sum(item.lag for item in after.partitions) or after.replay_in_progress
    ):
        if time.monotonic() >= deadline:
            break
        time.sleep(min(1, max(0, deadline - time.monotonic())))
        after = _stats(config["storage"])
    within_deadline = time.monotonic() <= deadline
    delta_points = after.persisted_points_total - before.persisted_points_total
    target_points = device_count * 500 * 10 * seconds
    throughput = delta_points / seconds
    matched: dict[str, int] = {}
    if device_count <= 100:
        left = micros(window_start)
        matched = coverage(
            config,
            actual_devices,
            first,
            left,
            left + seconds * 1_000_000,
            seconds,
            evidence_dir / f"capacity-{device_count}-coverage.jsonl",
        )
    measurements = {
        "matched_coverage": matched,
        "source_window_confirmed": upstream if device_count <= 100 else None,
        "drain_within_deadline": within_deadline,
        "generation_id": response.generation_id,
        "window_start": window_start.isoformat(),
        "source_after_seq": first,
        "scenario": str(device_count),
        "devices": device_count,
        "verified_dg_device_ids": actual_devices,
        "points_per_device": 500,
        "sample_hz": 10,
        "duration_s": seconds,
        "nominal_point_rate": device_count * 500 * 10,
        "persisted_delta_points": delta_points,
        "nominal_points": target_points,
        "persisted_points_per_s": throughput,
        "lag_remaining": sum(item.lag for item in after.partitions),
        "buffer_rows_remaining": after.buffer_rows,
        "latency_ms": {
            "p50": _latency(latencies_ms, 0.5),
            "p95": _latency(latencies_ms, 0.95),
            "p99": _latency(latencies_ms, 0.99),
        },
        "note": "RPC observation latency, not control or source-to-sink latency",
        "resource_observations": resources,
        "resource_limits_supplied": bool(scenario["resource_bounds"]),
        "progress": progress,
    }
    (evidence_dir / f"capacity-{device_count}.json").write_text(
        json.dumps(measurements, indent=2), encoding="utf-8"
    )
    assert progress and resources
    assert all(not item["blocked"] for item in progress)
    if device_count <= 100:
        assert scenario["min_persisted_fraction"] == 0.99
        assert 100 * matched["credited_points"] >= 99 * target_points
        assert 100 * matched["matched_points"] >= 99 * matched["source_points"]
        assert delta_points >= target_points * scenario["min_persisted_fraction"]
        assert after.partitions and not after.replay_in_progress
        assert not any(item.block_reason for item in after.partitions)
        assert after.buffer_rows == 0
        assert sum(item.lag for item in after.partitions) == 0
        if not upstream:
            pytest.fail("BLOCKED: missing reliable source window confirmation", pytrace=False)
        assert within_deadline, "Storage drain exceeded the shared deadline"
    else:
        # 300-device workload is boundary characterization, not an invented
        # production-capacity PASS requirement.
        assert delta_points > 0 and not after.replay_in_progress
    # 单独报告覆盖和排空，资源参数缺失不得覆盖已经完成的业务测量。
    measurements["coverage_and_drain"] = "PASS" if device_count <= 100 else "EXPLORATORY"
    measurements["resource_qualification"] = (
        "EXPLORATORY"
        if device_count > 100
        else "PASS"
        if scenario["resource_bounds"]
        else "BLOCKED"
    )
    (evidence_dir / f"capacity-{device_count}.json").write_text(
        json.dumps(measurements, indent=2), encoding="utf-8"
    )
    if device_count <= 100 and not scenario["resource_bounds"]:
        pytest.fail(
            "BLOCKED: capacity measured, resource limits pending qualification", pytrace=False
        )
