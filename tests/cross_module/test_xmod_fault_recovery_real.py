"""Real XMOD fault-window E/R: source remains independent of the paused outlet."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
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
)
from tests.cross_module.real_plc_contract import (
    collector_observation,
    verify_plc_protocol,
    verify_reliable_collector,
)
from tests.cross_module.test_xmod_tc_001_003_real import (
    _find_persisted_source_match,
    _observe_generation,
)
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.reconcile import reconcile_persisted
from tests.e2e.test_recovery import _docker, _recover
from tests.e2e.test_three_exit import _matching, _storage, _tdengine, _truth

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


@pytest.fixture
def int_manifest(request: pytest.FixtureRequest) -> Iterator[dict[str, Any]]:
    """故障用例独立部署，避免上一轮 NATS 中断的未决责任污染下一轮基线。"""
    from tests.cross_module.conftest import validate_int
    from tests.support.qualification_inputs import inputs

    with inputs("int", request.path.stem) as manifest:
        yield validate_int(manifest)


def _storage_time_tolerance(segment: dict[str, Any]) -> float:
    """Storage reconciliation is stricter than DG-to-PLC sampling alignment."""
    seconds = float(segment.get("storage_time_tolerance_seconds", 1.0))
    if not 0 <= seconds <= 1:
        raise ValueError("physical Storage time tolerance must be <= 1 second")
    return seconds


def _fault_window(
    manifest: dict[str, Any],
    segment: dict[str, Any],
    *,
    fault: str,
    persistent: bool,
) -> dict[str, Any]:
    role = manifest["roles"][fault]
    container = role["container"]
    project = role.get("project", manifest["project"])
    initial = docker_inspect(container, project)
    assert (
        initial["State"]["Running"] and not initial["State"]["Paused"]
    ), f"{fault}: refusing to alter a previously stopped or paused container"
    segment = {**segment, "nats": collector_observation(manifest, segment)}
    generator = segment["generator"]
    metadata = (("authorization", f"Bearer {require_token(generator['token_env'])}"),)
    recovery = segment["recovery"]
    duration = float(recovery["fault_seconds"])
    assert 2 <= duration <= 30, "a real, bounded outage duration must be declared"
    if persistent:
        verify_reliable_collector(manifest, segment)
    else:
        _observe_generation(manifest, segment, persistent=False)
    # Record the durable sequence fence while NATS is still reachable.
    sequence_fence = collector_stream_last_sequence(segment["nats"]) if persistent else 0
    beginning = datetime.now(UTC)
    started = None
    stopped_ok = False
    injected_at = None
    recovered_at = None
    truth: list[dict[str, Any]] = []
    with grpc.insecure_channel(generator["endpoint"]) as channel:
        api = dg_rpc.DataGeneratorServiceStub(channel)
        try:
            # 历史故障只隔离目标服务。先证明同代链路已通，再划定故障窗。
            if persistent:
                started = api.StartGeneration(
                    dg.StartGenerationRequest(scenario_id=generator["scenario_id"]),
                    metadata=metadata,
                    timeout=20,
                )
                assert started.accepted and started.generation_id
                _observe_generation(
                    manifest, segment, persistent=True, shared=(beginning, sequence_fence, started)
                )
                sequence_fence = collector_stream_last_sequence(segment["nats"])
            try:
                _docker("pause", container)
                assert docker_inspect(container, project)["State"]["Paused"]
                injected_at = datetime.now(UTC)
                if started is None:
                    started = api.StartGeneration(
                        dg.StartGenerationRequest(scenario_id=generator["scenario_id"]),
                        metadata=metadata,
                        timeout=20,
                    )
                    assert started.accepted and started.generation_id
                time.sleep(duration)
                stopped = api.StopGeneration(
                    dg.StopGenerationRequest(generation_id=started.generation_id),
                    metadata=metadata,
                    timeout=20,
                )
                assert stopped.accepted
                stopped_ok = True
                truth = [
                    row
                    for row in _truth(generator, started.generation_id, beginning)
                    if injected_at <= row["time"]
                    and row["device_id"] == segment["source_device_id"]
                    and row["point_id"] == segment["source_point_id"]
                ]
                assert truth, "no real source records were produced during the outage"
            finally:
                _recover(container, project)
                recovered_at = datetime.now(UTC)
        finally:
            if started is not None and started.accepted and not stopped_ok:
                # A failed assertion must not leave an active simulated PLC behind.
                api.StopGeneration(
                    dg.StopGenerationRequest(generation_id=started.generation_id),
                    metadata=metadata,
                    timeout=20,
                )
    inspected = docker_inspect(container, project)
    assert inspected["State"]["Running"] and not inspected["State"]["Paused"]
    assert injected_at is not None and recovered_at is not None
    if not persistent:
        # NATS Core realtime is intentionally not a replayable history store.
        # The outage window proves the source kept generating; after the
        # broker recovers, start a NEW generation and verify a real sample
        # through Collector JetStream observation and the Redis live outlet.
        resumed = _observe_generation(manifest, segment, persistent=False)
        resumed_at = datetime.fromisoformat(resumed["source_time"])
        assert resumed_at >= recovered_at, "recovery evidence predates NATS restoration"
        return {
            "fault": fault,
            "run_id": manifest["run_id"],
            "outage_generation_id": started.generation_id,
            "outage_source_count": len(truth),
            "fault_start": injected_at.isoformat(),
            "fault_recovered": recovered_at.isoformat(),
            "recovery_generation_id": resumed["generation_id"],
            "recovery_source_time": resumed["source_time"],
            "recovery_jetstream_batch_id": resumed["real_collector_jetstream_batch_id"],
            "recovery_observers": resumed["observers"],
            "realtime_outage_replayed": False,
            "verified_post_recovery_new_data": True,
        }
    timeout = float(recovery["settle_seconds"])
    assert 5 <= timeout <= 300
    deadline = time.monotonic() + timeout
    earliest_settle = time.monotonic() + min(10.0, timeout / 2)
    observed: dict[str, list[dict[str, Any]]] = {}
    matched: dict[str, Any] | None = None
    batch_ids: list[str] = []
    reconciled: dict[str, Any] | None = None
    direct: dict[str, Any] | None = None
    tolerance = segment["tolerance"]
    threshold = float(recovery["minimum_storage_fraction"])
    storage_time_tolerance = _storage_time_tolerance(segment)
    assert 0 < threshold <= 1
    # Fault-window identity is derived from accepted JetStream reliable batches,
    # not from the DG physics integrator's internal timestep cadence.
    while time.monotonic() < deadline:
        batch_ids, nats_rows = read_collector_batches_window(
            segment["nats"],
            after_sequence=sequence_fence,
            since=injected_at,
            until=recovered_at,
        )
        nats_rows = [
            row
            for row in nats_rows
            if row["device_id"] == segment["source_device_id"]
            and row["point_id"] == segment["source_point_id"]
        ]
        observed = {"nats": nats_rows}
        observed["tdengine"] = _tdengine(segment["tdengine"])
        observed["storage_rpc"] = _storage(
            segment["storage"],
            beginning - timedelta(seconds=2),
            datetime.now(UTC) + timedelta(seconds=5),
        )
        physical = _find_persisted_source_match(
            truth,
            nats_rows,
            observed["storage_rpc"],
            observed["tdengine"],
            source_seconds=float(tolerance["seconds"]),
            storage_seconds=storage_time_tolerance,
            relative=float(tolerance["value_relative"]),
        )
        matched = physical["sample"] if physical else None
        if nats_rows:
            reconciled = reconcile_persisted(
                nats_rows,
                observed["storage_rpc"],
                max_time_error_seconds=storage_time_tolerance,
                relative_value_error=float(tolerance["value_relative"]),
            )
            # This is a physical readback, independently verified via the
            # Storage RPC. Also require the TDengine direct endpoint to
            # contain each source sample; neither Kafka ACK nor PubAck
            # establishes final persistence.
            direct = reconcile_persisted(
                nats_rows,
                observed["tdengine"],
                max_time_error_seconds=storage_time_tolerance,
                relative_value_error=float(tolerance["value_relative"]),
            )
            if (
                matched is not None
                and reconciled["coverage_fraction"] >= threshold
                and direct["coverage_fraction"] >= threshold
                and time.monotonic() >= earliest_settle
            ):
                break
        time.sleep(2)
    assert matched is not None, {
        "fault": fault,
        "generation": started.generation_id,
        "dg_count": len(truth),
        "dg_to_js": sum(
            _matching(
                truth,
                [row],
                seconds=float(tolerance["seconds"]),
                relative=float(tolerance["value_relative"]),
            )
            for row in observed["nats"]
        ),
        "counts": {k: len(v) for k, v in observed.items()},
        "rpc": reconciled,
        "td": direct,
    }
    evidence: dict[str, Any] = {
        "fault": fault,
        "run_id": manifest["run_id"],
        "generation_id": started.generation_id,
        "fault_start": injected_at.isoformat(),
        "fault_recovered": recovered_at.isoformat(),
        "matched_sample_id": matched["sample_id"],
        "matched_batch_id": matched["batch_id"],
        "dg_physics_window_count": len(truth),
        "matched_source_time": matched["time"].isoformat(),
        "matched_source_value": matched["value"],
        "matched_source_quality": matched["quality"],
        "collector_jetstream_batch_ids": batch_ids,
        "reliable_sample_count": len(observed["nats"]),
        "real_observers": {k: len(v) for k, v in observed.items()},
        "kafka_ack_as_persistence": False,
    }
    assert reconciled is not None, "no accepted reliable JetStream samples in fault window"
    assert direct is not None, "no direct TDengine reconciliation"
    assert reconciled["coverage_fraction"] >= threshold, reconciled
    assert direct["coverage_fraction"] >= threshold, direct
    evidence["persistence_reconciliation"] = reconciled
    evidence["tdengine_reconciliation"] = direct
    evidence["minimum_storage_fraction"] = threshold
    evidence["storage_time_tolerance_seconds"] = storage_time_tolerance
    return evidence


@pytest.mark.parametrize("protocol", ["modbus", "iec104", "ads"])
@pytest.mark.int_tc("XMOD-TC-001-01")
def test_xmod_001_nats_outage_and_source_driven_recovery(
    int_manifest: dict[str, Any],
    int_segment: dict[str, Any],
    int_evidence_dir: Path,
    protocol: str,
) -> None:
    assert int_segment["protocol"] == protocol
    verify_plc_protocol(int_manifest, int_segment)
    evidence = _fault_window(int_manifest, int_segment, fault="nats", persistent=False)
    (int_evidence_dir / f"xmod-001-nats-recovery-{protocol}.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )


@pytest.mark.parametrize(
    ("fault", "protocol"),
    [
        pytest.param("kafka", "modbus", id="kafka-modbus"),
        pytest.param("kafka", "iec104", id="kafka-iec104"),
        pytest.param("kafka", "ads", id="kafka-ads"),
        pytest.param("storage", "modbus", id="storage-modbus"),
        pytest.param("storage", "iec104", id="storage-iec104"),
        pytest.param("storage", "ads", id="storage-ads"),
    ],
)
@pytest.mark.int_tc("XMOD-TC-003-01")
def test_xmod_003_storage_backpressure_and_replay(
    int_manifest: dict[str, Any],
    int_segment: dict[str, Any],
    int_evidence_dir: Path,
    protocol: str,
    fault: str,
) -> None:
    assert int_segment["protocol"] == protocol
    verify_plc_protocol(int_manifest, int_segment)
    evidence = _fault_window(int_manifest, int_segment, fault=fault, persistent=True)
    (int_evidence_dir / f"xmod-003-{fault}-recovery-{protocol}.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )
