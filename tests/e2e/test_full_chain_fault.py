"""Real source-driven recovery: shared DG excitation survives middleware faults."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as storage_rpc
from tests.e2e.capacity_coverage import watermark
from tests.e2e.conftest import docker_inspect, evidence_directory, live_environment, require_token
from tests.e2e.fault_history import (
    compare_history,
    fault_inputs,
    history_rows,
    kafka_prefix,
    slot_bounds,
)
from tests.e2e.reconcile import reconcile_fault_slots
from tests.e2e.test_recovery import _docker, _recover
from tests.e2e.test_three_exit import (
    _dcems,
    _DcemsWindow,
    _matching,
    _RedisWindow,
    _storage,
    _tdengine,
    _truth,
)
from tests.support.gateway_trace import live_reads

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


@pytest.fixture(name="live_e2e")
def isolated_fault_stack(request: pytest.FixtureRequest) -> Iterator[dict[str, Any]]:
    """各故障从完整栈开始。同一用例的中断、恢复与回读使用同一代。"""
    yield from live_environment(request)


@pytest.fixture(name="evidence_dir")
def isolated_fault_evidence(
    live_e2e: dict[str, Any], request: pytest.FixtureRequest
) -> Iterator[Path]:
    yield from evidence_directory(live_e2e, request)


def _storage_stats(config: dict[str, Any]) -> storage.GetStorageStatsResponse:
    with grpc.insecure_channel(config["endpoint"]) as channel:
        stub = storage_rpc.StorageServiceStub(channel)
        return stub.GetStorageStats(
            storage.GetStorageStatsRequest(wind_farm_id=config["wind_farm_id"]),
            metadata=(("authorization", f"Bearer {require_token(config['token_env'])}"),),
            timeout=20,
        )


def _progress(stats: storage.GetStorageStatsResponse) -> dict[str, Any]:
    """区分持续输入、消费滞后、重放及阻塞。"""
    return {
        "time": datetime.now(UTC).isoformat(),
        "buffer_rows": stats.buffer_rows,
        "persisted": stats.persisted_points_total,
        "replay": stats.replay_in_progress,
        "unknown": stats.write_unknown_total,
        "schema_conflicts": stats.schema_conflicts_total,
        "partitions": [
            {
                "topic": p.topic,
                "epoch": p.assignment_epoch,
                "partition": p.partition,
                "committed": p.committed_next_offset,
                "confirmed": p.last_confirmed_offset,
                "lag": p.lag,
                "block": p.block_reason,
                "blocked_offset": p.blocked_offset if p.HasField("blocked_offset") else None,
            }
            for p in stats.partitions
        ],
    }


def _watermarks(stats: storage.GetStorageStatsResponse) -> dict[tuple[str, int], int]:
    """提取各分区下一偏移量，拒绝空分配、重复分区及无效游标。"""
    marks: dict[tuple[str, int], int] = {}
    for p in stats.partitions:
        key = (p.topic, p.partition)
        if not p.topic or p.partition < 0 or p.committed_next_offset < 0 or key in marks:
            return {}
        marks[key] = p.committed_next_offset + p.lag
    return marks


def _prefix_drained(
    stats: storage.GetStorageStatsResponse, marks: dict[tuple[str, int], int]
) -> bool:
    if not marks or _watermarks(stats).keys() != marks.keys() or stats.replay_in_progress:
        return False
    for p in stats.partitions:
        target = marks[p.topic, p.partition]
        if (
            p.block_reason
            or p.HasField("blocked_offset")
            or p.committed_next_offset < target
            or p.last_confirmed_offset < target - 1
        ):
            return False
    return True


class _DrainWindow:
    """物理覆盖仍在等待时保留首次达标及其原始快照。"""

    def __init__(
        self,
        baseline: dict[tuple[str, int], int],
        frozen: storage.GetStorageStatsResponse,
        started: float,
    ) -> None:
        self.started = started
        self.deadline = started + 120
        self.marks = _watermarks(frozen)
        self.stable = (
            bool(baseline)
            and baseline.keys() == self.marks.keys()
            and all(self.marks[k] >= v for k, v in baseline.items())
        )
        self.first: dict[str, Any] | None = None
        self.observe(frozen)

    def observe(self, stats: storage.GetStorageStatsResponse) -> None:
        now = time.monotonic()
        if (
            self.first is None
            and now <= self.deadline
            and self.stable
            and _prefix_drained(stats, self.marks)
        ):
            self.first = {"elapsed_s": now - self.started, "progress": _progress(stats)}


def _drained(stats: storage.GetStorageStatsResponse) -> bool:
    return (
        bool(stats.partitions)
        and not stats.replay_in_progress
        and not stats.buffer_rows
        and not any(p.lag or p.block_reason for p in stats.partitions)
    )


class _OutletError(AssertionError):
    """定位失败出口，诊断只保留样本标识和异常类型。"""

    def __init__(self, outlet: str, cause: AssertionError | ValueError) -> None:
        self.outlet = outlet
        super().__init__(f"{outlet}: {cause}")


def _outlets(
    config: dict[str, Any],
    start: datetime,
    end: datetime,
    window: _RedisWindow,
) -> dict[str, list[dict[str, Any]]]:
    rows: dict[str, list[dict[str, Any]]] = {}
    try:
        outlet = "dcems"
        rows[outlet] = _dcems(config[outlet], since=start, transition=window.transition)
        outlet = "redis"
        rows[outlet] = window.observe(config[outlet])
        outlet = "tdengine"
        rows[outlet] = _tdengine(config[outlet], since=start)
        outlet = "storage_rpc"
        rows[outlet] = _storage(config["storage"], start, end)
    except (AssertionError, ValueError) as exc:
        raise _OutletError(outlet, exc) from exc
    return rows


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


def _repeat_proof(
    truth: list[dict[str, Any]],
    outlets: dict[str, list[dict[str, Any]]],
    tolerance: dict[str, Any],
    first: dict[str, datetime],
    transition: _DcemsWindow,
) -> bool:
    """每次读回均匹配同一源，第二次要求源和各出口时标都前进。"""
    if first and transition.last_invalid is not None and first["dcems"] <= transition.last_invalid:
        first.clear()
    fresh = {
        name: [r for r in rows if name not in first or r["time"] > first[name]]
        for name, rows in outlets.items()
    }
    candidates = [r for r in truth if not first or r["time"] > first["source"]]
    # 同批历史可能一次带回多个时标。首证从最早可证的样本开始，避免吞掉次证。
    match = _one_source_at_every_exit(
        sorted(candidates, key=lambda r: r["time"], reverse=True), fresh, tolerance
    )
    if not match:
        return False
    repeated = bool(first)
    first["source"] = match["time"]
    for name, rows in fresh.items():
        first[name] = min(
            r["time"]
            for r in rows
            if _matching(
                [match],
                [r],
                seconds=float(tolerance["seconds"]),
                relative=float(tolerance["value_relative"]),
            )
        )
    if repeated:
        transition.confirmed = first["dcems"]
        with transition.path.open("a", encoding="utf-8") as stream:
            stream.write(
                json.dumps(
                    {
                        "confirmed": {k: v.isoformat() for k, v in first.items()},
                        "elapsed_s": time.monotonic() - transition.started,
                    }
                )
                + "\n"
            )
    return repeated


def _check_freshness(
    path: Path,
    *,
    redis_at: datetime,
    started: datetime,
    checked: datetime,
    rows: list[dict[str, Any]],
    limit: timedelta,
) -> None:
    """按真实协议读回匹配的源时间判定实时年龄，历史查询单独留证。"""
    newest = max((row["time"] for row in rows), default=None)
    record = {
        "redis_at": redis_at.isoformat(),
        "redis_age_s": (started - redis_at).total_seconds(),
        "query_started": started.isoformat(),
        "query_finished": checked.isoformat(),
        "query_s": (checked - started).total_seconds(),
        "dcems_at": newest.isoformat() if newest else None,
        "age_at_start_s": (started - newest).total_seconds() if newest else None,
        "age_at_end_s": (checked - newest).total_seconds() if newest else None,
        "limit_s": limit.total_seconds(),
        "rows": len(rows),
        "protocol_read": rows[-1].get("wire") if rows else None,
        "source_candidates": rows[-1].get("candidates") if rows else None,
    }
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record) + "\n")
    assert newest is not None, "DCEMS measurement disappeared after recovery"
    assert newest <= checked, "DCEMS future timestamp after recovery"
    assert checked - newest <= limit, f"DCEMS stale after recovery: {record}"


def _wait_common(
    config: dict[str, Any],
    generation_id: str,
    since: datetime,
    timeout: float,
    diagnostic: Path,
    *,
    baseline: bool = False,
    recovery: bool = False,
    progress: Callable[[], object] | None = None,
) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    """同一阶段内等待四条读回路径，保留各出口的新鲜样本数和匹配情况。"""
    requested_at = since
    window: _RedisWindow | None = None
    transition = (
        _DcemsWindow(diagnostic.with_suffix(".quality.jsonl")) if baseline or recovery else None
    )
    deadline = time.monotonic() + timeout
    first: dict[str, datetime] = {}
    tolerance = config["tolerance"]
    truth: list[dict[str, Any]] = []
    observed: dict[str, list[dict[str, Any]]] = {}
    while time.monotonic() < deadline:
        if progress is not None:
            progress()
        truth = [r for r in _truth(config["generator"], generation_id, since) if r["time"] >= since]
        if not truth:
            time.sleep(0.2)
            continue
        if window is None:
            # 启动请求可能早于首个实际发布的模型点。恢复和扰动必须从事件本身验收。
            if baseline:
                since = min(row["time"] for row in truth)
            window = _RedisWindow(since, transition)
        try:
            outlets = _outlets(config, since, requested_at + timedelta(minutes=5), window)
        except _OutletError as exc:
            diagnostic.write_text(
                json.dumps(
                    {
                        "generation_id": generation_id,
                        "requested_at": requested_at.isoformat(),
                        "since": since.isoformat(),
                        "baseline": baseline,
                        "outlet": exc.outlet,
                        "error_type": type(exc.__cause__).__name__,
                        "device_id": truth[0]["device_id"],
                        "point_id": truth[0]["point_id"],
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            raise
        observed = {
            key: [
                r
                for r in rows
                if r["time"] >= since
                and (
                    transition is None
                    or transition.last_invalid is None
                    or r["time"] > transition.last_invalid
                )
            ]
            for key, rows in outlets.items()
        }
        assert observed.keys() == {"dcems", "redis", "tdengine", "storage_rpc"}
        if not recovery:
            matched = _one_source_at_every_exit(truth, observed, tolerance)
            if matched and time.monotonic() <= deadline:
                return matched, observed
        else:
            assert transition is not None
            if (
                _repeat_proof(truth, observed, tolerance, first, transition)
                and time.monotonic() <= deadline
            ):
                assert transition.confirmed is not None
                matched = next(row for row in truth if row["time"] == first["source"])
                # 两次历史匹配不能证明当前值新鲜。确认时立即取证，随后保留原观察截止点。
                while True:
                    assert window is not None
                    fresh = window.observe(config["redis"])
                    started = datetime.now(UTC)
                    assert fresh, "Redis empty after recovery"
                    redis_at = max(r["time"] for r in fresh)
                    assert (
                        timedelta(0) <= started - redis_at < timedelta(milliseconds=500)
                    ), "Redis stale after recovery"
                    tail = _dcems(config["dcems"], since=since, transition=transition)
                    assert tail and max(r["time"] for r in tail) <= datetime.now(
                        UTC
                    ), "missing or future DCEMS history"
                    cutoff = max(since, transition.last_invalid or since)
                    actual = live_reads(
                        config,
                        _truth(config["generator"], generation_id, cutoff),
                        cutoff,
                        datetime.now(UTC),
                    )
                    _check_freshness(
                        diagnostic.with_suffix(".freshness.jsonl"),
                        redis_at=redis_at,
                        started=started,
                        checked=datetime.now(UTC),
                        rows=actual,
                        limit=timedelta(seconds=float(tolerance["seconds"])),
                    )
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    time.sleep(min(1.0, remaining))
                    if progress is not None:
                        progress()
                return matched, observed
        time.sleep(0.5)
    details = {
        "generation_id": generation_id,
        "since": since.isoformat(),
        "requested_at": requested_at.isoformat(),
        "baseline": baseline,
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
    if "storage" in config:
        try:
            details["storage"] = _progress(_storage_stats(config["storage"]))
        except grpc.RpcError as exc:
            details["storage_rpc_error"] = exc.code().name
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
            _, pre_fault = _wait_common(
                config,
                started.generation_id,
                beginning,
                90,
                evidence_dir / f"{fault}-baseline.json",
                baseline=True,
            )

            phase = max(r["time"] for r in pre_fault["redis"])
            baseline = _storage_stats(storage_cfg)
            baseline_progress = _progress(baseline)
            container = config[fault]["container"]
            project = config["infrastructure_project"]
            docker_inspect(container, project)
            if fault == "redis":
                simulation = config["simulation_redis"]["container"]
                assert simulation != container
                docker_inspect(simulation, config["infrastructure_project"])
                after_seq = asyncio.run(watermark(config["nats"]))
            injected_at = datetime.now(UTC)
            try:
                _docker("pause", container)
                assert docker_inspect(container, project)["State"]["Paused"]
                time.sleep(7)
            finally:
                _recover(container, project)

            recovered_at = datetime.now(UTC)
            recovery_start = time.monotonic()
            # 同一源恢复后保留完整观察窗口，再停止本次发生器进行尾部排空。
            # 保留 Collector、Sink、Kafka 和 Storage，禁止重置消费组或清空缓存。
            trace = evidence_dir / f"{fault}-storage.jsonl"

            def sample_progress() -> storage.GetStorageStatsResponse:
                stats = _storage_stats(storage_cfg)
                with trace.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(_progress(stats)) + "\n")
                return stats

            matched, observed = _wait_common(
                config,
                started.generation_id,
                recovered_at,
                30 if fault == "redis" else 150,
                evidence_dir / f"{fault}-recovery.json",
                recovery=fault == "redis",
                progress=sample_progress if fault == "redis" else None,
            )
            live = _progress(sample_progress())
            while (remaining := 30 - (time.monotonic() - recovery_start)) > 0:
                time.sleep(min(remaining, 2))
                live = _progress(sample_progress())
        finally:
            stopped = api.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=metadata,
                timeout=20,
            )
            assert stopped.accepted, stopped

        source_during_fault = [
            item
            for item in _truth(source, started.generation_id, beginning)
            if injected_at - timedelta(milliseconds=100)
            <= item["time"]
            < recovered_at + timedelta(milliseconds=100)
        ]
        assert source_during_fault, "physical Generator produced no fault-window truth"
        threshold = float(config["recovery"]["min_source_persisted_fraction"][fault])
        assert 0 <= threshold <= 1
        # 空缓冲可能早于上游重放。固定故障窗口和分母，等待持久化追平。
        drain_start = time.monotonic()
        frozen = sample_progress()
        frozen_progress = _progress(frozen)
        window = _DrainWindow(_watermarks(baseline), frozen, drain_start)
        accepted = None
        outlets: dict[str, Any] = {}
        if fault == "redis":
            left, right = slot_bounds(phase, injected_at, recovered_at)
            accepted = fault_inputs(
                config, started.generation_id, after_seq, left, right, evidence_dir
            )
        while True:
            after = sample_progress()
            window.observe(after)
            tail = _progress(after)
            if accepted is not None:
                sql, durable = history_rows(config, left, right, evidence_dir)
                outlets = {
                    "sql": compare_history(accepted, sql),
                    "rpc": compare_history(accepted, durable),
                }
            else:
                durable = _storage(
                    storage_cfg,
                    injected_at - timedelta(seconds=2),
                    recovered_at + timedelta(seconds=2),
                )
            reconciliation = reconcile_fault_slots(
                source_during_fault,
                durable,
                acquired=accepted,
                anchor=phase,
                start=injected_at,
                end=recovered_at,
                max_time_error_seconds=float(config["tolerance"]["storage_seconds"]),
                relative_value_error=float(config["tolerance"]["value_relative"]),
            )
            verified = all(
                not (r["missing"] or r["extra"] or r["duplicates"]) for r in outlets.values()
            )
            within_deadline = time.monotonic() <= window.deadline
            drained = window.first is not None
            if (
                drained and verified and reconciliation["coverage_fraction"] >= threshold
            ) or time.monotonic() >= window.deadline:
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
                    "live_observation_end": live,
                    "baseline": baseline_progress,
                    "frozen": frozen_progress,
                    "prefix_drained": drained,
                    "first_prefix_drain": window.first,
                    "tail_prefix_drained": _prefix_drained(after, window.marks),
                    "global_idle": _drained(after),
                    "tail": tail,
                    "buffer_rows": after.buffer_rows,
                    "partition_lag": sum(p.lag for p in after.partitions),
                    "source_durable_reconciliation": reconciliation,
                    "approved_min_fraction": threshold,
                    "durable_outlets": outlets,
                    "history_within_deadline": within_deadline,
                    "kafka_ack_as_persistence_proof": False,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        assert drained and _prefix_drained(after, window.marks), _progress(after)
        assert verified, outlets
        if accepted is not None:
            assert within_deadline, "故障历史未在排空期限内核实"
            kafka_prefix(config, evidence_dir, accepted, window.marks, left, right)
        assert after.persisted_points_total >= before.persisted_points_total
        assert (
            not reconciliation["off_grid"] and not reconciliation["duplicate_persisted"]
        ), reconciliation
        assert reconciliation["coverage_fraction"] >= threshold, reconciliation
