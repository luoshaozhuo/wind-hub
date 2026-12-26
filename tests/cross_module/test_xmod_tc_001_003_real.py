"""XMOD-001/003: real PLC simulator to Sink and physical Storage persistence."""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.cross_module.real_nats_observer import (
    collector_stream_last_sequence,
    read_collector_batches_window,
    read_last_collector_batch,
)
from tests.cross_module.real_plc_contract import (
    collector_observation,
    verify_plc_protocol,
    verify_reliable_collector,
)
from tests.e2e.conftest import require_token
from tests.e2e.reconcile import reconcile_persisted
from tests.e2e.test_three_exit import _matching, _redis, _storage, _tdengine, _truth

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.docker,
    pytest.mark.real_service,
    pytest.mark.slow,
]


def _find_persisted_source_match(
    truth: list[dict[str, Any]],
    collector: list[dict[str, Any]],
    storage_rpc: list[dict[str, Any]],
    tdengine: list[dict[str, Any]],
    *,
    source_seconds: float,
    storage_seconds: float,
    relative: float,
) -> dict[str, Any] | None:
    """Require the SAME JetStream source identity in both physical readbacks."""
    for row in collector:
        if not _matching(truth, [row], seconds=source_seconds, relative=relative):
            continue
        rpc = reconcile_persisted(
            [row],
            storage_rpc,
            max_time_error_seconds=storage_seconds,
            relative_value_error=relative,
        )
        sql = reconcile_persisted(
            [row],
            tdengine,
            max_time_error_seconds=storage_seconds,
            relative_value_error=relative,
        )
        if (
            rpc["matched"] == sql["matched"] == 1
            and rpc["duplicate_persisted"] == sql["duplicate_persisted"] == 0
        ):
            return {"sample": row, "storage_rpc": rpc, "tdengine": sql}
    return None


def _observe_generation(
    manifest: dict[str, Any],
    segment: dict[str, Any],
    *,
    persistent: bool,
    shared: tuple[datetime, int, Any] | None = None,
) -> dict[str, Any]:
    segment = {**segment, "nats": collector_observation(manifest, segment)}
    generator = segment["generator"]
    assert generator["device_id"] == segment["source_device_id"]
    assert generator["point_id"] == segment["source_point_id"]
    if shared is not None:
        since, sequence_fence, started = shared
    else:
        since = datetime.now(UTC)
        sequence_fence = collector_stream_last_sequence(segment["nats"])
    with grpc.insecure_channel(generator["endpoint"]) as channel:
        api = dg_rpc.DataGeneratorServiceStub(channel)
        metadata = (("authorization", f"Bearer {require_token(generator['token_env'])}"),)
        if shared is None:
            started = api.StartGeneration(
                dg.StartGenerationRequest(scenario_id=generator["scenario_id"]),
                metadata=metadata,
                timeout=20,
            )
            assert started.accepted and started.generation_id
        try:
            deadline = time.monotonic() + float(segment.get("settle_seconds", 120))
            truth: list[dict[str, Any]] = []
            observed: dict[str, list[dict[str, Any]]] = {}
            tolerance = segment["tolerance"]
            while time.monotonic() < deadline:
                truth = _truth(generator, started.generation_id, since)
                if truth:
                    if persistent:
                        start = since - timedelta(seconds=5)
                        until = datetime.now(UTC) + timedelta(seconds=5)
                        observed = {
                            "tdengine": _tdengine(segment["tdengine"]),
                            "storage_rpc": _storage(segment["storage"], start, until),
                        }
                    else:
                        observed = {"redis": _redis(segment["redis"])}
                    physical_match = None
                    if persistent:
                        batch_ids, nats_rows = read_collector_batches_window(
                            segment["nats"],
                            after_sequence=sequence_fence,
                            since=since,
                            until=datetime.now(UTC),
                        )
                        nats_rows = [
                            row
                            for row in nats_rows
                            if row["device_id"] == generator["device_id"]
                            and row["point_id"] == generator["point_id"]
                        ]
                        observed["nats"] = nats_rows
                        if nats_rows:
                            physical_match = _find_persisted_source_match(
                                truth,
                                nats_rows,
                                observed["storage_rpc"],
                                observed["tdengine"],
                                source_seconds=float(tolerance["seconds"]),
                                storage_seconds=float(
                                    segment.get("storage_time_tolerance_seconds", 1)
                                ),
                                relative=float(tolerance["value_relative"]),
                            )
                        matching = physical_match["sample"] if physical_match else None
                        batch_id = matching["batch_id"] if matching else ""
                    else:
                        batch_id, nats_rows = read_last_collector_batch(segment["nats"])
                        observed["nats"] = nats_rows
                        matching = next(
                            (
                                row
                                for row in truth
                                if all(
                                    _matching(
                                        [row],
                                        values,
                                        seconds=float(tolerance["seconds"]),
                                        relative=float(tolerance["value_relative"]),
                                    )
                                    for values in observed.values()
                                )
                            ),
                            None,
                        )
                        # Latest JetStream and latest Redis need not be the same
                        # instant. Reconcile by immutable source identity within
                        # this Generation's read-only sequence-fenced window.
                        if matching is None and observed["redis"]:
                            _, window_rows = read_collector_batches_window(
                                segment["nats"],
                                after_sequence=sequence_fence,
                                since=since,
                                until=datetime.now(UTC),
                            )
                            redis_sample = observed["redis"][0]
                            candidates = [
                                item
                                for item in window_rows
                                if item["sample_id"] == redis_sample["sample_id"]
                            ]
                            matching = next(
                                (
                                    source
                                    for source in truth
                                    if _matching(
                                        [source],
                                        [redis_sample],
                                        seconds=float(tolerance["seconds"]),
                                        relative=float(tolerance["value_relative"]),
                                    )
                                    and _matching(
                                        [source],
                                        candidates,
                                        seconds=float(tolerance["seconds"]),
                                        relative=float(tolerance["value_relative"]),
                                    )
                                ),
                                None,
                            )
                            if matching is not None:
                                batch_id = candidates[0]["batch_id"]
                                observed["nats"] = candidates
                    if matching is not None:
                        return {
                            "tc": "XMOD-TC-003-01" if persistent else "XMOD-TC-001-01",
                            "run_id": manifest["run_id"],
                            "generation_id": started.generation_id,
                            "first_source_time": min(row["time"] for row in truth).isoformat(),
                            "source_time": matching["time"].isoformat(),
                            "source_value": matching["value"],
                            "source_quality": matching["quality"],
                            "device_id": matching["device_id"],
                            "point_id": matching["point_id"],
                            "physical_storage_verified": persistent,
                            "real_collector_jetstream_batch_id": batch_id,
                            "sample_id": matching.get("sample_id"),
                            "physical_reconciliation": (
                                {
                                    "storage_rpc": physical_match["storage_rpc"],
                                    "tdengine": physical_match["tdengine"],
                                }
                                if physical_match
                                else None
                            ),
                            "kafka_ack_is_persistence": False,
                            "observers": {key: len(rows) for key, rows in observed.items()},
                        }
                time.sleep(2)
            pytest.fail(
                "FAIL: source generation was not observed through every required real endpoint; "
                + json.dumps(
                    {
                        "truth_samples": len(truth),
                        "outlet_counts": {key: len(rows) for key, rows in observed.items()},
                        "latest_redis_sample_id": (
                            observed["redis"][0].get("sample_id") if observed.get("redis") else None
                        ),
                    }
                )
            )
        finally:
            if shared is None:
                stopped = api.StopGeneration(
                    dg.StopGenerationRequest(generation_id=started.generation_id),
                    metadata=metadata,
                    timeout=20,
                )
                assert stopped.accepted


@pytest.mark.parametrize("protocol", ["modbus", "iec104", "ads"])
@pytest.mark.int_tc("XMOD-TC-001-01")
def test_xmod_tc_001_real_plc_collector_nats_sink(
    int_manifest: dict[str, Any], int_segment: dict[str, Any], int_evidence_dir: Path, protocol: str
) -> None:
    """Real PLC (G2+DG) measurement must reach Sink via Collector and NATS."""
    assert int_segment["protocol"] == protocol
    verify_plc_protocol(int_manifest, int_segment)
    evidence = _observe_generation(int_manifest, int_segment, persistent=False)
    (int_evidence_dir / f"xmod-001-{protocol}.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )


@pytest.mark.parametrize("protocol", ["modbus", "iec104", "ads"])
@pytest.mark.int_tc("XMOD-TC-003-01")
def test_xmod_tc_003_real_sink_kafka_storage_tdengine(
    int_manifest: dict[str, Any], int_segment: dict[str, Any], int_evidence_dir: Path, protocol: str
) -> None:
    """Only TDengine independent SQL AND the formal Storage RPC prove persistence."""
    assert int_segment["protocol"] == protocol
    verify_plc_protocol(int_manifest, int_segment)
    verify_reliable_collector(int_manifest, int_segment)
    evidence = _observe_generation(int_manifest, int_segment, persistent=True)
    (int_evidence_dir / f"xmod-003-{protocol}.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )


@pytest.mark.int_tc("XMOD-TC-001-01")
def test_xmod_tc_001_mixed_plc_protocols_run_concurrently(
    int_manifest: dict[str, Any], int_segment: dict[str, Any], int_evidence_dir: Path
) -> None:
    """Three distinct real PLC protocol tasks must coexist without cross-device data."""
    variants = int_segment["protocols"]
    for variant in variants.values():
        verify_reliable_collector(int_manifest, variant)
    protocols = ("modbus", "iec104", "ads")
    assert set(variants) >= set(protocols)
    device_ids = {variants[name]["source_device_id"] for name in protocols}
    subjects = {variants[name]["nats"]["subject"] for name in protocols}
    redis_keys = {variants[name]["redis"]["key"] for name in protocols}
    assert (
        len(device_ids) == len(subjects) == len(redis_keys) == 3
    ), "mixed PLC protocols must not alias one device, NATS subject or Redis key"
    for name in protocols:
        verify_plc_protocol(int_manifest, variants[name])
    generators = [variants[name]["generator"] for name in protocols]
    generator = generators[0]
    assert len({(g["endpoint"], g["scenario_id"], g["token_env"]) for g in generators}) == 1
    fences = {name: collector_stream_last_sequence(variants[name]["nats"]) for name in protocols}
    since = datetime.now(UTC)
    with grpc.insecure_channel(generator["endpoint"]) as channel:
        api = dg_rpc.DataGeneratorServiceStub(channel)
        metadata = (("authorization", f"Bearer {require_token(generator['token_env'])}"),)
        started = api.StartGeneration(
            dg.StartGenerationRequest(scenario_id=generator["scenario_id"]),
            metadata=metadata,
            timeout=20,
        )
        assert started.accepted and started.generation_id
        try:
            with ThreadPoolExecutor(max_workers=3) as pool:
                pending = {
                    name: pool.submit(
                        _observe_generation,
                        int_manifest,
                        variants[name],
                        persistent=False,
                        shared=(since, fences[name], started),
                    )
                    for name in protocols
                }
                observed = {name: pending[name].result() for name in protocols}
        finally:
            stopped = api.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=metadata,
                timeout=20,
            )
            assert stopped.accepted
    first_source_times = [
        datetime.fromisoformat(item["first_source_time"]) for item in observed.values()
    ]
    assert (
        max(first_source_times) - min(first_source_times)
    ).total_seconds() <= 30, "PLC protocols did not begin generating concurrently"
    assert len({item["real_collector_jetstream_batch_id"] for item in observed.values()}) == 3
    (int_evidence_dir / "xmod-001-mixed-plc.json").write_text(
        json.dumps(
            {"run_id": int_manifest["run_id"], "protocols": observed},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
