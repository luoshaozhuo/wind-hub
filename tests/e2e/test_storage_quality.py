"""D10 quality semantics from real source failures, never fabricated Kafka rows.

A quality scenario must create an actual isolated protocol/collector fault.
The physical wide-row bitmap is read through the formal Storage RPC.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import grpc
import pytest
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as storage_rpc
from storage_service.domain.quality_bitmap import PointQuality, unpack_quality_bitmap
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.fault_history import compare_history, history_rows
from tests.e2e.test_dcems_control import running_generation

# running_generation 是跨模块 pytest fixture：导入即在本模块注册，供参数注入。
__all__ = ["running_generation"]

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

QUALITY = {
    "BAD": PointQuality.BAD,
    "UNCERTAIN": PointQuality.UNCERTAIN,
    "NOT_COLLECTED": PointQuality.NOT_COLLECTED,
}


def _timestamp(t: datetime) -> Timestamp:
    value = Timestamp()
    value.FromDatetime(t)
    return value


def _quality_rows(
    manifest: dict[str, Any],
    start: datetime,
    end: datetime,
) -> list[dict[str, Any]]:
    config = manifest["storage"]
    token = require_token(config["token_env"])
    cursor = ""
    seen: set[str] = set()
    results: list[dict[str, Any]] = []
    with grpc.insecure_channel(config["endpoint"]) as channel:
        stub = storage_rpc.StorageServiceStub(channel)
        for _ in range(1000):
            page = stub.QuerySamples(
                storage.QuerySamplesRequest(
                    filter=storage.StorageFilter(
                        wind_farm_id=config["wind_farm_id"],
                        device_ids=[config["device_id"]],
                        point_ids=[config["point_id"]],
                        data_level=storage.STORAGE_DATA_LEVEL_PROTOCOL,
                        start_time=_timestamp(start),
                        end_time=_timestamp(end),
                    ),
                    page_size=200,
                    page_token=cursor,
                ),
                metadata=(("authorization", f"Bearer {token}"),),
                timeout=25,
            )
            for group in page.groups:
                assert group.device_id == config["device_id"]
                index = [
                    i for i, col in enumerate(group.columns) if col.point_id == config["point_id"]
                ]
                assert len(index) == 1
                for row in group.rows:
                    quality = unpack_quality_bitmap(
                        row.quality,
                        len(group.columns),
                    )[index[0]]
                    value = row.values[index[0]]
                    results.append(
                        {
                            "time": row.sample_time.ToDatetime(tzinfo=UTC),
                            "quality": int(quality),
                            "value_present": value.WhichOneof("value") is not None,
                        }
                    )
            if not page.next_page_token:
                assert page.complete
                return results
            assert not page.complete and page.next_page_token not in seen
            seen.add(page.next_page_token)
            cursor = page.next_page_token
    raise AssertionError("Storage quality pagination did not terminate")


@pytest.mark.parametrize("quality", tuple(QUALITY))
def test_real_protocol_failure_produces_correct_persisted_quality(
    live_e2e: dict[str, Any], evidence_dir: Path, running_generation: str, quality: str
) -> None:
    manifest = live_e2e
    case = manifest["storage_quality_cases"][quality]
    assert case["expected_quality"] == quality
    from tests.support.qualification_stack import docker

    role = case["fault_role"]
    assert role == "quality_source"
    container = manifest[role]["container"]
    state = docker_inspect(container, manifest["business_project"])
    assert state["Config"]["Labels"]["com.docker.compose.service"] == "quality-source"
    assert state["Image"] == manifest["first_party_image_id"]
    hold = int(case["hold_seconds"])
    assert 5 <= hold <= 30

    def switch(value: str) -> None:
        assert value in {*QUALITY, "GOOD"}
        docker(
            "exec",
            container,
            "python",
            "-c",
            "from pathlib import Path; import sys; p=Path('/tmp/qualification-mode'); "
            "p.write_text(sys.argv[1]); assert p.read_text()==sys.argv[1]",
            value,
        )

    # 冷启动断连也会产生 BAD。先确认本轮正常样本落库，再完整施加故障。
    baseline = datetime.now(UTC)
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        rows = _quality_rows(manifest, baseline, datetime.now(UTC))
        normal = [
            row for row in rows if row["quality"] == int(PointQuality.GOOD) and row["value_present"]
        ]
        if normal:
            before = normal[-1]["time"]
            break
        time.sleep(1)
    else:
        raise AssertionError("missing persisted GOOD baseline before quality injection")

    try:
        switch(quality)
        started_at = datetime.now(UTC)
        time.sleep(hold)
    finally:
        switch("GOOD")
    ended_at = datetime.now(UTC)
    deadline = time.monotonic() + 90
    evidence: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        rows = _quality_rows(
            manifest,
            started_at - timedelta(seconds=2),
            ended_at + timedelta(seconds=30),
        )
        evidence = [
            item
            for item in rows
            if started_at <= item["time"] <= ended_at and item["quality"] == int(QUALITY[quality])
        ]
        restored = [
            row
            for row in rows
            if row["time"] > ended_at
            and row["quality"] == int(PointQuality.GOOD)
            and row["value_present"]
        ]
        if evidence and restored:
            right = restored[0]["time"] + timedelta(microseconds=1)
            sql, rpc = history_rows(manifest, before, right, evidence_dir)
            required = {(before, "GOOD"), (restored[0]["time"], "GOOD")} | {
                (row["time"], quality) for row in evidence
            }
            if all(
                required <= {(r["time"], r["quality"]) for r in output} for output in (sql, rpc)
            ):
                comparison = compare_history(rpc, sql)
                if not any(comparison[k] for k in ("duplicates", "extra", "missing")) and len(
                    {r["time"] for r in rpc}
                ) == len(rpc):
                    break
        time.sleep(2)
    else:
        raise AssertionError(f"{quality}: missing same-window GOOD / fault / GOOD at SQL or RPC")
    assert evidence, f"real protocol/collector fault did not produce {quality} in Storage"
    if quality == "NOT_COLLECTED":
        assert all(
            not item["value_present"] for item in evidence
        ), "NOT_COLLECTED must not invent a collected numeric measurement"
    (evidence_dir / f"storage-quality-{quality.lower()}.json").write_text(
        json.dumps(
            {
                "quality": quality,
                "generation_id": running_generation,
                "fault_role": case["fault_role"],
                "baseline_good": before.isoformat(),
                "restored_good": restored[0]["time"].isoformat(),
                "fault_start": started_at.isoformat(),
                "fault_end": ended_at.isoformat(),
                "matches": [
                    {
                        "time": row["time"].isoformat(),
                        "quality_code": row["quality"],
                        "value_present": row["value_present"],
                    }
                    for row in evidence
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
