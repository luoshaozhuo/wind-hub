"""D10 business fault injection with one continuous physical source and three exits."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.e2e.capacity_coverage import watermark
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.fault_history import (
    assert_outage,
    compare_history,
    fault_inputs,
    history_rows,
    kafka_prefix,
)
from tests.e2e.reconcile import reconcile_persisted
from tests.e2e.test_full_chain_fault import (
    _drained,
    _DrainWindow,
    _prefix_drained,
    _progress,
    _storage_stats,
    _wait_common,
    _watermarks,
)
from tests.e2e.test_recovery import _docker, _recover
from tests.e2e.test_three_exit import _storage, _truth

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

FAULT_ROLES = (
    "collector",
    "sink",
    "storage",
    "gateway_g2",
    "dcems_server",
)


def _owned_service(manifest: dict[str, Any], role: str) -> tuple[str, str]:
    if role == "gateway_g2":
        return manifest["gateway_g2"]["container"], manifest["business_project"]
    if role == "dcems_server":
        return manifest["dcems"]["server_container"], manifest["dcems"]["compose_project"]
    return manifest["services"][role]["container"], manifest["business_project"]


@pytest.mark.parametrize("role", FAULT_ROLES)
def test_real_business_outage_does_not_make_stale_three_exit_data_new(
    live_e2e: dict[str, Any],
    evidence_dir: Path,
    role: str,
) -> None:
    manifest = live_e2e
    source = manifest["generator"]
    docker_inspect(source["container"], manifest["business_project"])
    container, project = _owned_service(manifest, role)
    docker_inspect(container, project)
    begun = datetime.now(UTC)
    before_stats = _storage_stats(manifest["storage"])
    metadata = (("authorization", f"Bearer {require_token(source['token_env'])}"),)
    with grpc.insecure_channel(source["endpoint"]) as channel:
        rpc = dg_rpc.DataGeneratorServiceStub(channel)
        started = rpc.StartGeneration(
            dg.StartGenerationRequest(scenario_id=source["scenario_id"]),
            metadata=metadata,
            timeout=20,
        )
        assert started.accepted and started.generation_id
        try:
            _wait_common(
                manifest,
                started.generation_id,
                begun,
                100,
                evidence_dir / f"{role}-baseline.json",
                baseline=True,
            )
            baseline = _watermarks(_storage_stats(manifest["storage"]))
            held_seconds = int(manifest["recovery"]["fault_hold_seconds"])
            assert 5 <= held_seconds <= 30
            if role == "gateway_g2":
                assert manifest["simulation_redis"]["container"] != manifest["redis"]["container"]
                after_seq = asyncio.run(watermark(manifest["nats"]))
            injected_at = datetime.now(UTC)
            try:
                _docker("pause", container)
                assert docker_inspect(container, project)["State"]["Paused"]
                paused = datetime.now(UTC)
                time.sleep(held_seconds)
                resuming = datetime.now(UTC)
            finally:
                _recover(container, project)
            recovered_at = datetime.now(UTC)
            proof, independent = _wait_common(
                manifest,
                started.generation_id,
                recovered_at,
                30 if role == "gateway_g2" else 180,
                evidence_dir / f"{role}-recovery.json",
                recovery=role == "gateway_g2",
            )
            after_stats = _storage_stats(manifest["storage"])
            assert (
                after_stats.persisted_points_total > before_stats.persisted_points_total
            ), "Kafka ack alone must not count as TDengine durability"
            assert not any(item.block_reason for item in after_stats.partitions)
            (evidence_dir / f"business-fault-{role}.json").write_text(
                json.dumps(
                    {
                        "role": role,
                        "container": container,
                        "project": project,
                        "generation_id": started.generation_id,
                        "fault_at": injected_at.isoformat(),
                        "recovered_at": recovered_at.isoformat(),
                        "source_device": proof["device_id"],
                        "source_point": proof["point_id"],
                        "source_time": proof["time"].isoformat(),
                        "source_value": proof["value"],
                        "source_quality": proof["quality"],
                        "consumer_counts": {
                            name: len(samples) for name, samples in independent.items()
                        },
                        "persisted_delta": (
                            after_stats.persisted_points_total - before_stats.persisted_points_total
                        ),
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        finally:
            stopped = rpc.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=metadata,
                timeout=20,
            )
            assert stopped.accepted, stopped

    # 补充观察单独归档，不能将实时出口恢复外推为历史数据完整。
    drain_start = time.monotonic()
    frozen = _storage_stats(manifest["storage"])
    frozen_progress = _progress(frozen)
    window = _DrainWindow(baseline, frozen, drain_start)
    truth = [
        row
        for row in _truth(source, started.generation_id, begun)
        if injected_at <= row["time"] < recovered_at
    ]
    assert truth, "missing generator truth during business fault"
    accepted = None
    outlets: dict[str, Any] = {}
    if role == "gateway_g2":
        accepted = fault_inputs(
            manifest, started.generation_id, after_seq, injected_at, recovered_at, evidence_dir
        )
    while True:
        stats = _storage_stats(manifest["storage"])
        window.observe(stats)
        tail = _progress(stats)
        rows = _storage(
            manifest["storage"],
            injected_at - timedelta(seconds=2),
            recovered_at + timedelta(seconds=2),
        )
        match = reconcile_persisted(
            truth,
            rows,
            max_time_error_seconds=float(manifest["tolerance"]["storage_seconds"]),
            relative_value_error=float(manifest["tolerance"]["value_relative"]),
        )
        drained = window.first is not None
        complete = not match["missing"]
        if accepted is not None:
            sql, queried = history_rows(manifest, injected_at, recovered_at, evidence_dir)
            outlets = {
                "sql": compare_history(accepted, sql),
                "rpc": compare_history(accepted, queried),
            }
            complete = all(
                not (r["missing"] or r["extra"] or r["duplicates"]) for r in outlets.values()
            )
        within_deadline = time.monotonic() <= window.deadline
        if (drained and complete) or not within_deadline:
            break
        time.sleep(2)
    (evidence_dir / f"{role}-persistence.json").write_text(
        json.dumps(
            {
                "generation_id": started.generation_id,
                "frozen": frozen_progress,
                "tail": tail,
                "global_idle": _drained(stats),
                "prefix_drained": drained,
                "first_prefix_drain": window.first,
                "tail_prefix_drained": _prefix_drained(stats, window.marks),
                "source_durable_reconciliation": match,
                "durable_outlets": outlets,
                "history_within_deadline": within_deadline,
                "coverage_basis": "accepted_protocol" if accepted is not None else "source",
                "pause_confirmed": paused.isoformat(),
                "resume_requested": resuming.isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    assert drained and _prefix_drained(stats, window.marks), tail
    if accepted is not None:
        assert_outage(accepted, paused, resuming)
        assert complete and within_deadline, outlets
        kafka_prefix(manifest, evidence_dir, accepted, window.marks, injected_at, recovered_at)
