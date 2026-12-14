"""D10 business fault injection with one continuous physical source and three exits."""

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
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.test_full_chain_fault import (
    _one_source_at_every_exit,
    _outlets,
    _storage_stats,
)
from tests.e2e.test_recovery import _docker, _recover
from tests.e2e.test_three_exit import _RedisWindow, _truth

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

FAULT_ROLES = (
    "collector-realtime",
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
            window = _RedisWindow(begun)
            ready_deadline = time.monotonic() + 100
            while time.monotonic() < ready_deadline:
                truth = _truth(source, started.generation_id, begun)
                if not truth:
                    time.sleep(0.2)
                    continue
                if _one_source_at_every_exit(
                    truth,
                    _outlets(manifest, begun, begun + timedelta(minutes=5), window),
                    manifest["tolerance"],
                ):
                    break
            else:
                pytest.fail(f"baseline FL-DCEMS/Redis/TD not ready before {role} fault")

            held_seconds = int(manifest["recovery"]["fault_hold_seconds"])
            assert 5 <= held_seconds <= 30
            injected_at = datetime.now(UTC)
            try:
                _docker("pause", container)
                assert docker_inspect(container, project)["State"]["Paused"]
                time.sleep(held_seconds)
            finally:
                _recover(container, project)
            recovered_at = datetime.now(UTC)
            window = _RedisWindow(recovered_at)

            proof: dict[str, Any] | None = None
            independent: dict[str, list[dict[str, Any]]] = {}
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                truth_after = [
                    item
                    for item in _truth(source, started.generation_id, begun)
                    if item["time"] >= recovered_at
                ]
                independent = _outlets(
                    manifest,
                    injected_at - timedelta(seconds=2),
                    recovered_at + timedelta(minutes=5),
                    window,
                )
                proof = _one_source_at_every_exit(truth_after, independent, manifest["tolerance"])
                if proof is not None:
                    break
                time.sleep(2)
            assert proof is not None, (
                f"{role}: no common NEW physical DG sample confirmed after recovery"
            )
            after_stats = _storage_stats(manifest["storage"])
            assert after_stats.persisted_points_total > before_stats.persisted_points_total, (
                "Kafka ack alone must not count as TDengine durability"
            )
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
