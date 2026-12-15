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
    _redis,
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
    config: dict[str, Any], start: datetime, end: datetime, window: _RedisWindow | None = None
) -> dict[str, list[dict[str, Any]]]:
    return {
        "dcems": _dcems(config["dcems"]),
        "redis": window.observe(config["redis"]) if window else _redis(config["redis"]),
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
            window = _RedisWindow(beginning)
            baseline_deadline = time.monotonic() + 90
            while time.monotonic() < baseline_deadline:
                baseline = _truth(source, started.generation_id, beginning)
                if not baseline:
                    time.sleep(0.2)
                    continue
                if _one_source_at_every_exit(
                    baseline,
                    _outlets(config, beginning, beginning + timedelta(minutes=5), window),
                    config["tolerance"],
                ):
                    break
            else:
                pytest.fail(f"baseline three-outlet chain not ready before {fault} injection")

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
            window = _RedisWindow(recovered_at)
            deadline = time.monotonic() + 150
            observed: dict[str, list[dict[str, Any]]] = {}
            matched: dict[str, Any] | None = None
            while time.monotonic() < deadline:
                observed = _outlets(
                    config,
                    injected_at - timedelta(seconds=1),
                    recovered_at + timedelta(minutes=5),
                    window,
                )
                truth = [
                    item
                    for item in _truth(source, started.generation_id, beginning)
                    if item["time"] >= injected_at
                ]
                matched = _one_source_at_every_exit(truth, observed, config["tolerance"])
                if matched:
                    break
                time.sleep(2)
            assert (
                matched is not None
            ), f"{fault}: no single post-fault source sample reached all independent outlets"
            deadline = time.monotonic() + 120
            after = _storage_stats(storage_cfg)
            while (after.buffer_rows or sum(p.lag for p in after.partitions)) and (
                time.monotonic() < deadline
            ):
                time.sleep(2)
                after = _storage_stats(storage_cfg)
            assert not after.buffer_rows
            assert not any(p.lag or p.block_reason for p in after.partitions)
            assert after.persisted_points_total >= before.persisted_points_total
            source_during_fault = [
                item
                for item in _truth(source, started.generation_id, beginning)
                if injected_at <= item["time"] <= recovered_at
            ]
            assert source_during_fault, "physical Generator produced no fault-window truth"
            durable = _storage(
                storage_cfg,
                injected_at - timedelta(seconds=2),
                recovered_at + timedelta(minutes=2),
            )
            reconciliation = reconcile_persisted(
                source_during_fault,
                durable,
                max_time_error_seconds=float(config["tolerance"]["storage_seconds"]),
                relative_value_error=float(config["tolerance"]["value_relative"]),
            )
            threshold = float(config["recovery"]["min_source_persisted_fraction"][fault])
            assert 0 <= threshold <= 1
            assert reconciliation["coverage_fraction"] >= threshold, reconciliation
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
        finally:
            stopped = api.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=metadata,
                timeout=20,
            )
            assert stopped.accepted, stopped
