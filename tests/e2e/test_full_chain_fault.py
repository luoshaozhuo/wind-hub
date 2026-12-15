"""Real source-driven recovery: shared DG excitation survives middleware faults."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as storage_rpc
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.reconcile import reconcile_persisted
from tests.e2e.test_recovery import _docker, _recover
from tests.e2e.test_three_exit import (
    _dcems,
    _matching,
    _RedisWindow,
    _storage,
    _tdengine,
    _truth,
)

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _storage_stats(config: dict[str, Any]) -> storage.GetStorageStatsResponse:
    with grpc.insecure_channel(config["endpoint"]) as channel:
        stub = storage_rpc.StorageServiceStub(channel)
        return stub.GetStorageStats(
            storage.GetStorageStatsRequest(wind_farm_id=config["wind_farm_id"]),
            metadata=(("authorization", f"Bearer {require_token(config['token_env'])}"),),
            timeout=20,
        )


def _outlets(
    config: dict[str, Any], start: datetime, end: datetime, window: _RedisWindow
) -> dict[str, list[dict[str, Any]]]:
    return {
        "dcems": _dcems(config["dcems"]),
        "redis": window.observe(config["redis"]),
        "tdengine": _tdengine(config["tdengine"]),
        "storage_rpc": _storage(config["storage"], start, end),
    }


def _one_source_at_every_exit(
    truth: list[dict[str, Any]],
    outlets: dict[str, list[dict[str, Any]]],
    tolerance: dict[str, Any],
) -> dict[str, Any] | None:
    seconds = float(tolerance["seconds"])
    relative = float(tolerance["value_relative"])
    return next(
        (
            source
            for source in reversed(truth)
            if all(
                _matching([source], observed, seconds=seconds, relative=relative)
                for observed in outlets.values()
            )
        ),
        None,
    )


def _wait_common(
    config: dict[str, Any],
    generation_id: str,
    since: datetime,
    timeout: float,
    diagnostic: Path,
) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    """同一阶段内等待四条读回路径，保留各出口的新鲜样本数和匹配情况。"""
    window = _RedisWindow(since)
    deadline = time.monotonic() + timeout
    tolerance = config["tolerance"]
    truth: list[dict[str, Any]] = []
    observed: dict[str, list[dict[str, Any]]] = {}
    while time.monotonic() < deadline:
        truth = [r for r in _truth(config["generator"], generation_id, since) if r["time"] >= since]
        if not truth:
            time.sleep(0.2)
            continue
        observed = {
            key: [r for r in rows if r["time"] >= since]
            for key, rows in _outlets(config, since, since + timedelta(minutes=5), window).items()
        }
        assert observed.keys() == {"dcems", "redis", "tdengine", "storage_rpc"}
        matched = _one_source_at_every_exit(truth, observed, tolerance)
        if matched:
            return matched, observed
        time.sleep(0.5)
    details = {
        "generation_id": generation_id,
        "since": since.isoformat(),
        "source_count": len(truth),
        "outlets": {
            name: {
                "fresh": len(rows),
                "any_match": _matching(
                    truth,
                    rows,
                    seconds=float(tolerance["seconds"]),
                    relative=float(tolerance["value_relative"]),
                ),
            }
            for name, rows in observed.items()
        },
    }
    diagnostic.write_text(json.dumps(details, indent=2), encoding="utf-8")
    pytest.fail(f"No common fresh source sample: {details}")


@pytest.mark.parametrize("fault", ["nats", "kafka", "redis", "tdengine"])
def test_fault_recovers_every_final_exit_without_replacing_source(
    live_e2e: dict[str, Any], evidence_dir: Path, fault: str
) -> None:
    config = live_e2e
    source = config["generator"]
    storage_cfg = config["storage"]
    docker_inspect(source["container"], config["business_project"])
    docker_inspect(storage_cfg["container"], config["business_project"])
    for name in ("nats", "kafka", "redis", "tdengine"):
        docker_inspect(config[name]["container"], config["infrastructure_project"])
    docker_inspect(config["dcems"]["db_container"], config["dcems"]["compose_project"])
    beginning = datetime.now(UTC)
    before = _storage_stats(storage_cfg)
    token = require_token(source["token_env"])
    metadata = (("authorization", f"Bearer {token}"),)
    with grpc.insecure_channel(source["endpoint"]) as channel:
        api = dg_rpc.DataGeneratorServiceStub(channel)
        started = api.StartGeneration(
            dg.StartGenerationRequest(scenario_id=source["scenario_id"]),
            metadata=metadata,
            timeout=20,
        )
        assert started.accepted and started.generation_id, started
        try:
            _wait_common(
                config,
                started.generation_id,
                beginning,
                90,
                evidence_dir / f"{fault}-baseline.json",
            )

            container = config[fault]["container"]
            project = config["infrastructure_project"]
            docker_inspect(container, project)
            injected_at = datetime.now(UTC)
            try:
                _docker("pause", container)
                assert docker_inspect(container, project)["State"]["Paused"]
                time.sleep(5)
            finally:
                _recover(container, project)

            recovered_at = datetime.now(UTC)
            matched, observed = _wait_common(
                config,
                started.generation_id,
                recovered_at,
                150,
                evidence_dir / f"{fault}-recovery.json",
            )
            source_during_fault = [
                item
                for item in _truth(source, started.generation_id, beginning)
                if injected_at <= item["time"] <= recovered_at
            ]
            assert source_during_fault, "physical Generator produced no fault-window truth"
            threshold = float(config["recovery"]["min_source_persisted_fraction"][fault])
            assert 0 <= threshold <= 1
            # 空缓冲可能早于上游重放。固定故障窗口和分母，等待持久化追平。
            deadline = time.monotonic() + 120
            while True:
                after = _storage_stats(storage_cfg)
                durable = _storage(
                    storage_cfg,
                    injected_at - timedelta(seconds=2),
                    recovered_at + timedelta(seconds=2),
                )
                reconciliation = reconcile_persisted(
                    source_during_fault,
                    durable,
                    max_time_error_seconds=float(config["tolerance"]["storage_seconds"]),
                    relative_value_error=float(config["tolerance"]["value_relative"]),
                )
                drained = not after.buffer_rows and not any(
                    p.lag or p.block_reason for p in after.partitions
                )
                if (
                    drained and reconciliation["coverage_fraction"] >= threshold
                ) or time.monotonic() >= deadline:
                    break
                time.sleep(2)
            (evidence_dir / f"full-chain-fault-{fault}.json").write_text(
                json.dumps(
                    {
                        "fault": fault,
                        "generation_id": started.generation_id,
                        "fault_start": injected_at.isoformat(),
                        "fault_end": recovered_at.isoformat(),
                        "matched_device": matched["device_id"],
                        "matched_point": matched["point_id"],
                        "matched_time": matched["time"].isoformat(),
                        "matched_value": matched["value"],
                        "matched_quality": matched["quality"],
                        "final_outlets": {name: len(rows) for name, rows in observed.items()},
                        "persisted_delta_points": (
                            after.persisted_points_total - before.persisted_points_total
                        ),
                        "buffer_rows": after.buffer_rows,
                        "partition_lag": sum(p.lag for p in after.partitions),
                        "source_durable_reconciliation": reconciliation,
                        "approved_min_fraction": threshold,
                        "kafka_ack_as_persistence_proof": False,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            assert drained
            assert after.persisted_points_total >= before.persisted_points_total
            assert reconciliation["coverage_fraction"] >= threshold, reconciliation
        finally:
            stopped = api.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=metadata,
                timeout=20,
            )
            assert stopped.accepted, stopped
