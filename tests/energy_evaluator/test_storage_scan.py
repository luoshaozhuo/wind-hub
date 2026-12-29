"""用 Storage 按时标返回的原始行验证在线覆盖、重算和断点。"""

import asyncio
from contextlib import closing
from unittest.mock import Mock

import grpc
import pytest

from contracts import energy_evaluator_pb2 as rpc
from contracts import storage_service_pb2 as storage
from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.history import History
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger
from energy_evaluator.infrastructure.adapters.outbound.queries import Queries
from energy_evaluator.infrastructure.bindings import prepare
from energy_evaluator.infrastructure.replay import compute
from energy_evaluator.infrastructure.storage_scan import Scanner, continuous
from tests.energy_evaluator.plans import POINTS, setup_config

pytestmark = [pytest.mark.module, pytest.mark.functional]
dev = "wtg_001"
source = DeviceSource(
    "collector",
    frozenset({"task"}),
    "dev_" + "b" * 64,
    "pt_" + "a" * 64,
    "wind_turbine",
    POINTS,
    "k",
)


def setup(ledger, history):
    cfg = setup_config()
    del cfg.tasks[1]
    binding = prepare(cfg, {"k": {dev: source}}, "domain")["farm", "k"].plans["a", dev]
    tasks = Tasks(ledger, cfg)
    scanner = Scanner(tasks, history, "rev")
    scanner.started = 60_000_000
    return scanner, binding


def page(ledger):
    q = rpc.EventQuery(coverage_only=True)
    q.scope.farm_id = "farm"
    q.scope.target_scope = "DEVICE"
    q.scope.target_ids.append(dev)
    q.scope.window.start.FromSeconds(59)
    q.scope.window.end.FromSeconds(190)
    return Queries(ledger).page(q, Grant("auditor", "farm", frozenset({("DEVICE", dev)})))


def data(steps=(), missing=()):
    for i in range(595, 1811):
        if i in missing:
            continue
        v = 10 + sum(10 for t in steps if i >= t)
        yield i * 100000, {"target": v, "actual": v, "wind": 10}, f"sample-{i}-{v}"


@pytest.mark.asyncio
async def test_storage_outage_then_recovery_replay_and_steps(tmp_path):
    token = "q" * 32
    offline = True
    steps = (602, 604, 611, 1199)

    async def read(request, context):
        assert dict(context.invocation_metadata())["authorization"] == "Bearer " + token
        if offline:
            await context.abort(grpc.StatusCode.UNAVAILABLE, "offline")
        result = storage.QuerySamplesResponse(complete=True)
        f = request.filter
        group = result.groups.add(
            wind_farm_id="farm",
            device_id=dev,
            point_table_id=f.point_table_id,
            device_type=f.device_type,
            data_level=f.data_level,
            schema_fingerprint="pinned",
        )
        for name, (point, unit) in POINTS.items():
            group.columns.add(point_id=name, business_point_id=point, unit=unit)
        for at, values, _ in data(steps):
            if f.start_time.ToMicroseconds() <= at < f.end_time.ToMicroseconds():
                row = group.rows.add(quality=b"\x15")
                row.sample_time.FromMicroseconds(at)
                for v in values.values():
                    row.values.add(value_i64=v)
        return result

    server = grpc.aio.server()
    server.add_generic_rpc_handlers(
        (
            grpc.method_handlers_generic_handler(
                storage.DESCRIPTOR.services_by_name["StorageService"].full_name,
                {
                    "QuerySamples": grpc.unary_unary_rpc_method_handler(
                        read,
                        request_deserializer=storage.QuerySamplesRequest.FromString,
                        response_serializer=storage.QuerySamplesResponse.SerializeToString,
                    )
                },
            ),
        )
    )
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        history = History(f"127.0.0.1:{port}", token)
        path = tmp_path / "db"
        with closing(Ledger(path)) as ledger:
            scanner, binding = setup(ledger, history)
            (job,) = scanner.schedule(binding, source, dev, 121000000)
            assert not await asyncio.to_thread(scanner.run, job, 121000000)
            failed = page(ledger).segments[0]
            assert failed.status == "UNAVAILABLE" and not failed.HasField("event_count")
        offline = False
        with closing(Ledger(path)) as ledger:
            scanner, binding = setup(ledger, history)
            for now in (181000000, 182000000, 183000000):
                for job in scanner.schedule(binding, source, dev, now):
                    assert await asyncio.to_thread(scanner.run, job, now)
            segments = page(ledger).segments
            assert [s.event_count for s in segments[-2:]] == [0, 4]
            assert (
                segments[-1].revision == 2 and segments[-1].window.end == segments[-2].window.start
            )
            events = [
                ledger.detail("farm", row[0]).summary
                for row in ledger.db.execute("SELECT id FROM ee_event ORDER BY start_us")
            ]
            assert len(events) == 4
            assert (
                events[0].reason == "TRUNCATED"
                and events[0].observed_end.ToMicroseconds() == 60400000
            )
            assert events[-1].window.end.ToMicroseconds() > 120000000
            replay = await asyncio.to_thread(
                compute, history, (binding, source, 60_000_000, 120_000_000), "rev"
            )
            assert [x.metrics for x in events] == [f.detail.summary.metrics for f in replay]
            assert [x.reason for x in events] == [f.detail.summary.reason for f in replay]
            assert ledger.db.execute("SELECT count(*) FROM ee_coverage").fetchone()[0] == len(
                segments
            )
    finally:
        await server.stop(0)


@pytest.mark.parametrize(
    "failure,status", [("empty", "NO_DATA"), ("gap", "PARTIAL"), ("bad", "BAD_QUALITY")]
)
def test_unknown_is_not_zero(tmp_path, failure, status):
    h = Mock()
    rows = list(data(missing=(610,) if failure == "gap" else ()))
    if failure == "bad":
        rows[10][1]["actual"] = None
    h.measurements.return_value = rows if failure != "empty" else []
    with closing(Ledger(tmp_path / "db")) as ledger:
        scanner, binding = setup(ledger, h)
        (job,) = scanner.schedule(binding, source, dev, 121000000)
        scanner.run(job, 121000000)
        segment = page(ledger).segments[0]
        assert segment.status == status and not segment.HasField("event_count")


def test_cross_minute_confirmation_keeps_prior_clock(tmp_path):
    from energy_evaluator.domain.services.continuous import Continuous
    from energy_evaluator.domain.services.energy import Price
    from energy_evaluator.domain.services.events import Settlement, Timing

    with closing(Ledger(tmp_path / "db")) as ledger:
        _, binding = setup(ledger, Mock())
        contract = Settlement(
            "contract",
            (0, 180000),
            "UTC",
            True,
            1,
            "energy",
            None,
            None,
            "CNY",
            "actual",
            10000,
            1000,
            "export",
            (),
        )
        plan = Continuous(
            Timing(0, 180000, 0),
            contract,
            dev,
            dev,
            {"active": "actual", "set": "target"},
            1000,
            "HOLD",
            1,
            1,
            0.5,
            None,
            None,
            None,
            {(0, 180000000): (Price(0, 1),)},
        )
        rows = [
            (i * 1000000, {"target": 10.0, "actual": 15.0 if 55 <= i < 68 else 10.0}, str(i))
            for i in range(120)
        ]
        first = continuous(binding, plan, rows[:60], 0, 60000000, None)
        second = continuous(binding, plan, rows[60:], 60000000, 120000000, first.state)
        assert first.violation == 0 and second.violation == 13
        from dataclasses import replace

        history = Mock()
        scanner, binding = setup(ledger, history)
        scanner.started = 0
        binding = replace(binding, plan=plan)
        history.measurements.return_value = rows[:60]
        scanner.run(scanner.schedule(binding, source, dev, 60000000)[0], 60000000)
        history.measurements.return_value = rows[60:]
        scanner.run(scanner.schedule(binding, source, dev, 120000000)[0], 120000000)
        assert page(ledger).segments[0].violation_seconds == 13
        rows[55][1]["actual"] = 10.0
        history.measurements.return_value = rows[:60]
        repair = scanner.schedule(binding, source, dev, 400000000)[0]
        assert repair.left == 0
        scanner.run(repair, 400000000)
        assert page(ledger).segments[0].reason == "PREDECESSOR"
        history.measurements.return_value = rows[60:]
        scanner.run(scanner.schedule(binding, source, dev, 401000000)[0], 401000000)
        assert page(ledger).segments[0].violation_seconds == 12


def test_same_storage_read_is_stable_and_correction_archives_previous_result(tmp_path):
    history = Mock()
    with closing(Ledger(tmp_path / "db")) as ledger:
        scanner, binding = setup(ledger, history)
        (job,) = scanner.schedule(binding, source, dev, 181000000)[:1]
        history.measurements.return_value = list(data((610,)))
        scanner.run(job, 181000000)
        original = ledger.db.execute("SELECT id FROM ee_event").fetchone()[0]
        job = scanner.schedule(binding, source, dev, 490000000)[-1]
        assert job.left == 60000000
        scanner.run(job, 490000000)
        assert ledger.db.execute("SELECT id FROM ee_event").fetchone()[0] == original
        history.measurements.return_value = list(data())
        job = scanner.schedule(binding, source, dev, 800000000)[-1]
        assert job.left == 60000000
        scanner.run(job, 800000000)
        assert page(ledger).segments[0].event_count == 0
        assert ledger.db.execute("SELECT count(*) FROM ee_event").fetchone()[0] == 0
        assert original in ledger.db.execute("SELECT evidence FROM ee_revision").fetchone()[0]


def test_stopped_task_rejects_stale_scan(tmp_path):
    history = Mock()
    history.measurements.return_value = list(data((610,)))
    with closing(Ledger(tmp_path / "db")) as ledger:
        scanner, binding = setup(ledger, history)
        job = scanner.schedule(binding, source, dev, 181000000)[0]
        report = job.query(history, 181000000)
        assert len(report.facts) == 1
        action = rpc.TaskAction(
            key=rpc.TaskKey(farm_id="farm", task_id="a"), request_id="stop", start=False
        )
        scanner.tasks.ready = True
        scanner.tasks.apply(action, Grant("operator", "farm", frozenset({("DEVICE", dev)})))
        scanner.save(job, report, 181000000)
        assert page(ledger).total == 0
        assert ledger.db.execute("SELECT count(*) FROM ee_event").fetchone()[0] == 0


def test_watermark_is_distinct_from_proven_gaps():
    from energy_evaluator.infrastructure.storage_scan import inspect_rows

    def inspect(*times):
        return inspect_rows([(at, {"actual": 1}, "sample") for at in times], 0, 40, 10)

    assert inspect(0, 10).status == "PENDING"
    assert inspect(0, 10).reason == "WATERMARK"
    assert inspect(0, 10, 40).reason == "TRAILING_GAP"
    assert inspect(0, 10, 30).reason == "SAMPLE_GAP"
    assert inspect(11, 20, 30).reason == "LEADING_GAP"
    assert inspect(0, 10, 20, 30).status == "COMPLETE"


@pytest.mark.parametrize(
    ("times", "reason"),
    [
        ([0, 100, 200, 300, 400], ""),
        ([0, 99, 201, 302, 400], ""),
        ([0, 100, 200, 349, 449], ""),
        ([0, 100, 200, 350, 450], "UNSTABLE_CADENCE"),
        ([0, 100, 200, 250, 350], "UNSTABLE_CADENCE"),
        ([0, 100, 300, 400, 500], "UNSTABLE_CADENCE"),
        ([0, 100, 100, 200], "SAMPLE_GAP"),
        ([0, 100, 90, 200], "SAMPLE_GAP"),
        ([0, 100], "INSUFFICIENT_SAMPLES"),
        ([0, 100, 200, 400, 600], "UNSTABLE_CADENCE"),
    ],
)
def test_storage_cadence(times, reason):
    from energy_evaluator.infrastructure.storage_scan import inspect_rows

    rows = [(t, {"actual": 1.0}, str(t)) for t in times]
    result = inspect_rows(rows, 0, times[-1] + 1, 300)
    assert result.reason == reason
    assert (result.status == "COMPLETE") == (not reason)


def test_unchanged_binding_two_rates_and_replay():
    from energy_evaluator.application.use_cases.replay import bounds, calculate, predecessor
    from energy_evaluator.infrastructure.storage_scan import tracking

    cfg = setup_config()
    for b in cfg.tasks[0].options.signal_bindings:
        b.max_gap_ms = 300
        assert "period_ms" not in b.DESCRIPTOR.fields_by_name
    for p in cfg.rules[0].options.parameters:
        if p.name == "pre_ms":
            p.number = 550
    binding = prepare(cfg, {"k": {dev: source}}, "domain")["farm", "k"].plans["a", dev]
    plan = binding.plan
    left, right = 60000000, 64000000
    start, end = bounds(plan, left, right)
    step = 62000000
    for period in (100000, 200000):
        rows = []
        for t in range(step - 4000000, step + 4000000, period):
            if start <= t <= end:
                power = 10.0 if t < step else 25.0
                rows.append((t, {"target": power, "actual": power, "wind": 10.0}, str(t)))
        assert predecessor(rows, step) == step - period
        assert predecessor(rows, step + 1) is None
        assert predecessor(rows, rows[0][0]) is None
        online = tracking(binding, plan, rows, left, right)
        assert online.status == "COMPLETE" and len(online.facts) == 1
        summary = online.facts[0].detail.summary
        assert not summary.HasField("expected_count")
        assert summary.original_verdict in ("PASS", "FAIL")
        for _ in range(2):
            (event,) = calculate(plan, left, right, rows)
            assert event.detail.reason == summary.reason
            assert event.detail.original_verdict == summary.original_verdict
            assert event.detail.sample_count == summary.sample_count
        broken = [r for r in rows if r[0] != step + period]
        assert tracking(binding, plan, broken, left, right).status == "PARTIAL"
        with pytest.raises(ValueError):
            calculate(plan, left, right, broken)


def test_cadence_across_segment_boundary():
    from energy_evaluator.infrastructure.storage_scan import inspect_rows

    rows = [(t, {"actual": 1.0}, str(t)) for t in range(100, 601, 100)]
    assert inspect_rows(rows, 100, 601, 300, 0).status == "COMPLETE"
    assert inspect_rows(rows, 100, 601, 300, -100).reason == "UNSTABLE_CADENCE"
    assert inspect_rows(rows, 100, 601, 99, 0).reason == "SAMPLE_GAP"


@pytest.mark.parametrize("late", [0, 50, 100])
@pytest.mark.parametrize("count", [219, 220, 221])
def test_step_window_uses_measured_edges(late, count):
    from energy_evaluator.application.use_cases.replay import (
        UnstableCadenceError,
        bounds,
        calculate,
    )
    from energy_evaluator.infrastructure.storage_scan import tracking

    cfg = setup_config()
    task = cfg.tasks[0]
    task.options.late_ms = late
    for b in task.options.signal_bindings:
        b.max_gap_ms = 300
    for p in cfg.rules[0].options.parameters:
        if p.name in {"pre_ms", "observe_ms", "stable_ms", "hold_ms"}:
            p.number = {"pre_ms": 1000, "observe_ms": 21000, "stable_ms": 20000, "hold_ms": 20000}[
                p.name
            ]
    binding = prepare(cfg, {"k": {dev: source}}, "domain")["farm", "k"].plans["a", dev]
    plan = binding.plan
    step = 60000000
    left, right = bounds(plan, step, step + 1)
    rows = []
    for i in range(-20, 231):
        at = step + i * 100000
        # 第 209 个间隔结束于右边界前 1.3 ms，下一次实测在边界后。
        if count < 221 and i > 0:
            at += round(i * 98700 / 209)
        if count == 219 and i == -10:
            at -= 1000
        if left <= at <= right:
            v = 10.0 if i < 0 else 25.0
            rows.append((at, {"target": v, "actual": v, "wind": 10.0}, str(i)))

    def scan(data):
        return tracking(binding, plan, data, step, step + 1000000)

    report = scan(rows)
    assert report.status == "COMPLETE"
    summary = report.facts[0].detail.summary
    assert summary.sample_count == count and summary.original_verdict == "PASS"
    for _ in range(2):
        (event,) = calculate(plan, step, step + 1, rows)
        assert event.detail.sample_count == count
        assert event.detail.original_verdict == summary.original_verdict
        assert not event.detail.gaps
    broken = [row for row in rows if row[2] != "50"]
    assert scan(broken).reason == "UNSTABLE_CADENCE"
    with pytest.raises(UnstableCadenceError):
        calculate(plan, step, step + 1, broken)
    changed = [(t, v if int(ref) < 100 else {**v, "target": 10.0}, ref) for t, v, ref in rows]
    cut = scan(changed).facts[0].detail.summary
    assert (cut.original_verdict, cut.reason) == ("INCOMPLETE", "TRUNCATED")


def test_startup_recovers_early_step_without_certifying_missing_minute(tmp_path):
    from energy_evaluator.infrastructure.storage_scan import tracking

    with closing(Ledger(tmp_path / "early")) as ledger:
        scanner, binding = setup(ledger, Mock())
        scanner.started = 68_000_000
        job = scanner.schedule(binding, source, dev, 95_000_000)[0]
        assert job.left == 60_000_000
        rows = [r for r in data((650,)) if r[0] >= 62_000_000]
        report = tracking(binding, binding.plan, rows, job.left, job.right)
        assert report.status == "PARTIAL" and report.reason == "LEADING_GAP"
        assert report.events is None and len(report.facts) == 1
        scanner.save(job, report, 95_000_000)
        assert (
            ledger.db.execute("SELECT count(*) FROM ee_event WHERE source='ONLINE'").fetchone()[0]
            == 1
        )
        assert scanner.tasks.states["a"].watermark_ms is None
        missing = [r for r in rows if r[0] != 65_100_000]
        assert not tracking(binding, binding.plan, missing, job.left, job.right).facts


def test_partial_minute_retries_observation_before_regular_repair(tmp_path):
    from unittest.mock import patch

    with (
        closing(Ledger(tmp_path / "partial")) as ledger,
        patch(
            "energy_evaluator.infrastructure.storage_scan.read",
            side_effect=lambda history, binding, device, start, end: [
                r for r in data((1199,)) if max(62_000_000, start) <= r[0] <= end
            ],
        ),
    ):
        history = Mock()
        scanner, binding = setup(ledger, history)
        now = 120_200_000
        job = scanner.schedule(binding, source, dev, now)[0]
        report = job.query(history, now)
        assert report.status == "PARTIAL" and report.waiting_observation
        scanner.save(job, report, now)
        assert ledger.db.execute("SELECT retry FROM ee_coverage").fetchone()[0] == now + 2_000_000
        tick = now + 2_000_000
        (retry,) = [j for j in scanner.schedule(binding, source, dev, tick) if j.left == job.left]
        report = retry.query(history, tick)
        assert report.status == "PARTIAL" and report.reason == "LEADING_GAP"
        assert not report.waiting_observation
        for _ in range(2):
            scanner.save(retry, report, tick)
        assert ledger.db.execute("SELECT retry FROM ee_coverage").fetchone()[0] == tick + 30_000_000
        assert (
            ledger.db.execute("SELECT count(*) FROM ee_event WHERE source='ONLINE'").fetchone()[0]
            == 1
        )
