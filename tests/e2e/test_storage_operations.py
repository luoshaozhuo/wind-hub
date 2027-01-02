"""Formal Storage history, aggregation and export against persisted DG data."""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as storage_rpc
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.test_three_exit import _matching, _storage, _truth

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _metadata(environment: str) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {require_token(environment)}"),)


def _timestamp(value: datetime) -> Timestamp:
    stamp = Timestamp()
    stamp.FromDatetime(value)
    return stamp


@pytest.fixture
def physical_history(live_e2e: dict[str, Any]) -> Iterator[tuple[str, datetime]]:
    config = live_e2e["generator"]
    docker_inspect(config["container"], live_e2e["business_project"])
    docker_inspect(live_e2e["storage"]["container"], live_e2e["business_project"])
    with grpc.insecure_channel(config["endpoint"]) as channel:
        generator = dg_rpc.DataGeneratorServiceStub(channel)
        started_at = datetime.now(UTC)
        started = generator.StartGeneration(
            dg.StartGenerationRequest(scenario_id=config["scenario_id"]),
            metadata=_metadata(config["token_env"]),
            timeout=15,
        )
        assert started.accepted and started.generation_id
        try:
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                source = _truth(config, started.generation_id, started_at)
                observed = _storage(
                    live_e2e["storage"],
                    # 同一栈的前一代可能仍有同值历史，预热只能使用本轮启动后的采样。
                    started_at,
                    started_at + timedelta(minutes=3),
                )
                if (
                    source
                    and observed
                    and _matching(
                        source,
                        observed,
                        seconds=float(live_e2e["tolerance"]["seconds"]),
                        relative=float(live_e2e["tolerance"]["value_relative"]),
                    )
                ):
                    break
                time.sleep(1)
            else:
                raise AssertionError("DG source not yet physically persisted to TDengine")
            yield started.generation_id, started_at
        finally:
            stopped = generator.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=_metadata(config["token_env"]),
                timeout=15,
            )
            assert stopped.accepted


def test_all_four_storage_aggregates_match_real_persisted_samples(
    live_e2e: dict[str, Any],
    physical_history: tuple[str, datetime],
    evidence_dir: Path,
) -> None:
    generation_id, since = physical_history
    config = live_e2e["storage"]
    # 以已持久化的最末时标固定半开区间，四次查询不再读入后续新增槽。
    start = since - timedelta(seconds=2)
    baseline = _storage(config, start, datetime.now(UTC))
    assert baseline
    end = max(row["time"] for row in baseline) + timedelta(milliseconds=1)
    persisted = _storage(config, start, end)
    assert persisted and all(start <= row["time"] < end for row in persisted)
    selector = storage.StorageFilter(
        wind_farm_id=config["wind_farm_id"],
        device_ids=[config["device_id"]],
        point_ids=[config["point_id"]],
        data_level=storage.STORAGE_DATA_LEVEL_PROTOCOL,
        start_time=_timestamp(start),
        end_time=_timestamp(end),
    )
    operations = {
        "COUNT": storage.STORAGE_AGGREGATION_COUNT,
        "MIN": storage.STORAGE_AGGREGATION_MIN,
        "MAX": storage.STORAGE_AGGREGATION_MAX,
        "AVG": storage.STORAGE_AGGREGATION_AVG,
    }
    evidence: dict[str, Any] = {}
    with grpc.insecure_channel(config["endpoint"]) as channel:
        rpc = storage_rpc.StorageServiceStub(channel)
        for name, operation in operations.items():
            reply = rpc.QueryAggregates(
                storage.QueryAggregatesRequest(
                    filter=selector,
                    aggregation=operation,
                    window_ms=60000,
                    page_size=200,
                ),
                metadata=_metadata(config["token_env"]),
                timeout=30,
            )
            assert reply.complete and not reply.next_page_token
            matched = [
                item
                for item in reply.items
                if item.device_id == config["device_id"]
                and item.column.point_id == config["point_id"]
            ]
            assert matched, f"{name} aggregation omitted persisted physical point"
            assert sum(item.good_count for item in matched) > 0
            rows: list[dict[str, Any]] = []
            for item in matched:
                window_start = item.window_start.ToDatetime(tzinfo=UTC)
                window_end = item.window_end.ToDatetime(tzinfo=UTC)
                assert window_end > window_start
                expected = [
                    row["value"] for row in persisted if window_start <= row["time"] < window_end
                ]
                assert expected, f"{name}: aggregate has no independently read samples"
                kind = item.result.WhichOneof("value")
                assert kind in {"value_i64", "value_u64", "value_f64"}
                actual = getattr(item.result, kind)
                assert item.good_count <= len(expected)
                assert item.valid_count <= len(expected)
                if name == "COUNT":
                    assert int(actual) == len(expected)
                elif name == "MIN":
                    assert math.isclose(float(actual), min(expected), rel_tol=1e-6, abs_tol=1e-6)
                elif name == "MAX":
                    assert math.isclose(float(actual), max(expected), rel_tol=1e-6, abs_tol=1e-6)
                else:
                    reference = sum(expected) / len(expected)
                    assert math.isclose(float(actual), reference, rel_tol=1e-6, abs_tol=1e-6)
                rows.append(
                    {
                        "window_start": window_start.isoformat(),
                        "window_end": window_end.isoformat(),
                        "count": len(expected),
                        "good_count": item.good_count,
                        "result_kind": kind,
                        "actual": str(actual),
                    }
                )
            evidence[name] = rows
    (evidence_dir / "storage-aggregates.json").write_text(
        json.dumps(
            {
                "generation_id": generation_id,
                "persisted_sample_count": len(persisted),
                "aggregations": evidence,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def _terminal_export(
    rpc: storage_rpc.StorageServiceStub,
    task_id: str,
    metadata: tuple[tuple[str, str], ...],
) -> storage.StorageTask:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        task = rpc.GetExportTask(
            storage.GetStorageTaskRequest(task_id=task_id),
            metadata=metadata,
            timeout=15,
        )
        if task.state in {
            storage.STORAGE_TASK_STATE_SUCCEEDED,
            storage.STORAGE_TASK_STATE_FAILED,
            storage.STORAGE_TASK_STATE_INTERRUPTED,
        }:
            return task
        time.sleep(1)
    raise AssertionError("Storage export did not reach a terminal state")


def test_storage_export_has_real_completed_artifact(
    live_e2e: dict[str, Any],
    physical_history: tuple[str, datetime],
    evidence_dir: Path,
) -> None:
    generation_id, since = physical_history
    config = live_e2e["storage"]
    metadata = _metadata(config.get("export_token_env", config["token_env"]))
    with grpc.insecure_channel(config["endpoint"]) as channel:
        rpc = storage_rpc.StorageServiceStub(channel)
        created = rpc.CreateExport(
            storage.CreateExportRequest(
                request_id=str(uuid4()),
                filter=storage.StorageFilter(
                    wind_farm_id=config["wind_farm_id"],
                    device_ids=[config["device_id"]],
                    point_ids=[config["point_id"]],
                    data_level=storage.STORAGE_DATA_LEVEL_PROTOCOL,
                    start_time=_timestamp(since - timedelta(seconds=2)),
                    end_time=_timestamp(since + timedelta(minutes=3)),
                ),
                export_format="csv",
            ),
            metadata=metadata,
            timeout=15,
        )
        assert created.task_id
        task = _terminal_export(rpc, created.task_id, metadata)
        digest = hashlib.sha256()
        offset = 0
        for block in rpc.ReadExport(
            storage.ExportReadRequest(
                task_id=task.task_id,
                artifact_id=task.artifact_id,
                wind_farm_id=config["wind_farm_id"],
            ),
            metadata=metadata,
            timeout=120,
        ):
            assert block.offset == offset and 0 < len(block.data) <= 1048576
            offset += len(block.data)
            digest.update(block.data)
        assert offset == task.size_bytes and digest.hexdigest() == task.sha256
    assert task.state == storage.STORAGE_TASK_STATE_SUCCEEDED, task
    assert task.size_bytes > 0 and task.sha256 and task.artifact_id
    assert task.integrity_verified, task
    (evidence_dir / "storage-export.json").write_text(
        json.dumps(
            {
                "generation_id": generation_id,
                "task_id": task.task_id,
                "size_bytes": task.size_bytes,
                "sha256": task.sha256,
                "artifact_id": task.artifact_id,
                "integrity_verified": task.integrity_verified,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def test_storage_backup_enforces_actual_enabled_contract(
    live_e2e: dict[str, Any],
    evidence_dir: Path,
) -> None:
    config = live_e2e["storage"]
    metadata = _metadata(config.get("backup_token_env", config["token_env"]))
    enabled = config["backup_enabled"]
    assert isinstance(enabled, bool)
    with grpc.insecure_channel(config["endpoint"]) as channel:
        rpc = storage_rpc.StorageServiceStub(channel)
        request = storage.CreateBackupRequest(
            request_id=str(uuid4()),
            wind_farm_id=config["wind_farm_id"],
        )
        if not enabled:
            with pytest.raises(grpc.RpcError) as error:
                rpc.CreateBackup(request, metadata=metadata, timeout=15)
            assert error.value.code() == grpc.StatusCode.FAILED_PRECONDITION
            return

        created = rpc.CreateBackup(request, metadata=metadata, timeout=20)
        assert created.task_id
        deadline = time.monotonic() + 180
        task = created
        while time.monotonic() < deadline:
            task = rpc.GetBackupTask(
                storage.GetStorageTaskRequest(task_id=created.task_id),
                metadata=metadata,
                timeout=20,
            )
            if task.state in {
                storage.STORAGE_TASK_STATE_SUCCEEDED,
                storage.STORAGE_TASK_STATE_FAILED,
                storage.STORAGE_TASK_STATE_INTERRUPTED,
            }:
                break
            time.sleep(1)
        assert task.state == storage.STORAGE_TASK_STATE_SUCCEEDED, task
        assert task.integrity_verified and task.artifact_path
        assert task.size_bytes > 0 and len(task.sha256) == 64
        (evidence_dir / "storage-backup.json").write_text(
            json.dumps(
                {
                    "task_id": task.task_id,
                    "state": "SUCCEEDED",
                    "artifact": task.artifact_path,
                    "size_bytes": task.size_bytes,
                    "sha256": task.sha256,
                    "integrity_verified": True,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
