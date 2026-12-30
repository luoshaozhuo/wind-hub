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
from energy_evaluator.infrastructure.replay import Replays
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


def setup(ledger, history, *, gap_ms=100):
    cfg = setup_config()
    del cfg.tasks[1]
    for signal in cfg.tasks[0].options.signal_bindings:
        signal.max_gap_ms = gap_ms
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


def sampling(summary):
    values = {m.name: m.value for m in summary.metrics if m.name.startswith("sample_interval_")}
    assert len(values) == 3
    return tuple(values[f"sample_interval_{name}_ms"] for name in ("median", "max", "p99"))


async def verify_replays(scanner, binding, history, events, *, gap):
    service = Mock(tasks=scanner.tasks)
    active = service.manager.current.resource
    active.config_hash = "rev"
    feed = Mock(plans={("a", dev): binding}, devices={binding.plan.source_device: source})
    active.feeds = {"collector": feed}
    access = Mock(grant=Grant("operator", "farm", frozenset({("DEVICE", dev)})))
    ledger = scanner.tasks.ledger
    worker = Replays(service, history)
    try:
        for i, persist in enumerate((True,) if gap else (False, False, True)):
            req = rpc.RangeRequest(task_id="a", request_id=f"run-{i}", persist=persist)
            req.scope.farm_id = "farm"
            req.scope.target_scope = "DEVICE"
            req.scope.target_ids.append(dev)
            req.scope.window.start.FromSeconds(60)
            req.scope.window.end.FromSeconds(120)
            op = worker.submit("StartReplay", req, access, lambda: None)
            async with asyncio.timeout(15):
                while op.state in {"QUEUED", "RUNNING", "PAUSED"}:
                    await asyncio.sleep(0.02)
                    op = worker.get(op.key, access)
            stored = [
                ledger.detail("farm", row[0]).summary
                for row in ledger.db.execute("SELECT id FROM ee_event ORDER BY start_us")
            ]
            if gap:
                assert op.state == "FAILED" and "历史时标不连续" in op.reason, op
                assert op.removed == 0 and stored == events
                continue
            assert op.state == "COMPLETED", op
            if not persist:
                assert stored == events
            else:
                assert op.removed == len(events)
            actual = stored if persist else op.preview
            assert [(s.window, s.metrics, s.reason, s.observed_end) for s in actual] == [
                (s.window, s.metrics, s.reason, s.observed_end) for s in events
            ]
    finally:
        await asyncio.to_thread(worker.close)


@pytest.mark.asyncio
@pytest.mark.parametrize("gap", [False, True])
async def test_storage_outage_then_recovery_replay_and_steps(tmp_path, gap):
    drop_page_start = False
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
        offset = int(request.page_token or "0")
        rows = [
            r
            for r in data(steps)
            if f.start_time.ToMicroseconds() <= r[0] < f.end_time.ToMicroseconds()
        ]
        end = offset + request.page_size
        if end < len(rows):
            result.complete = False
            result.next_page_token = str(end)
        if drop_page_start and offset == request.page_size:
            offset += 1
        for at, values, _ in rows[offset:end]:
            row = group.rows.add(quality=b"\x15")
            row.sample_time.FromMicroseconds(at - 35_000 if at == 61_300_000 else at)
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
            scanner, binding = setup(ledger, history, gap_ms=135)
            (job,) = scanner.schedule(binding, source, dev, 121000000)
            assert not await asyncio.to_thread(scanner.run, job, 121000000)
            failed = page(ledger).segments[0]
            assert failed.status == "UNAVAILABLE" and not failed.HasField("event_count")
        offline = False
        with closing(Ledger(path)) as ledger:
            scanner, binding = setup(ledger, history, gap_ms=135)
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
            # 从原始目标序列独立枚举，无须依赖在线事件清单。
            raw = list(data(steps))
            expected = [
                at
                for (_, prior, _), (at, current, _) in zip(raw, raw[1:], strict=False)
                if prior["target"] != current["target"]
            ]
            assert [s.window.start.ToMicroseconds() for s in events] == expected
            assert sampling(events[2]) == (100, 135, 135)
            drop_page_start = gap
            await verify_replays(scanner, binding, history, events, gap=gap)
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
        from energy_evaluator.application.use_cases.replay import calculate
        from energy_evaluator.domain.services.tracking import Window

        tail = [(i * 1_000_000, {"actual": 10.0, "target": 10.0}, str(i)) for i in range(120, 181)]
        third = continuous(binding, plan, tail[:-1], 120000000, 180000000, second.state)
        restored = Window.restore(third.state)
        restored.points["180000000"] = tail[-1][1]
        restored.refs["180000000"] = ["180"]
        (online,) = restored.advance(plan, 180000001)
        (historical,) = calculate(plan, 0, 180000000, rows + tail)
        assert online.detail.sample_count == historical.detail.sample_count == 180
        assert sampling(online.detail) == sampling(historical.detail) == (1000, 1000, 1000)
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


@pytest.mark.parametrize("restart", [False, True])
def test_stopped_task_rejects_stale_scan(tmp_path, monkeypatch, restart):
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
        stamp = scanner.tasks.states["a"].changed_ms
        monkeypatch.setattr(
            "energy_evaluator.infrastructure.persistence.tasks.now_ms", lambda: stamp
        )
        grant = Grant("operator", "farm", frozenset({("DEVICE", dev)}))
        scanner.tasks.apply(action, grant)
        if restart:
            action.start = True
            action.request_id = "resume"
            scanner.tasks.apply(action, grant)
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
        ([0, 100, 200, 350, 450], ""),
        ([0, 100, 200, 250, 350], ""),
        ([0, 100, 300, 400, 500], ""),
        ([0, 100, 100, 200], "SAMPLE_GAP"),
        ([0, 100, 90, 200], "SAMPLE_GAP"),
        ([0, 100], "INSUFFICIENT_SAMPLES"),
        ([0, 100, 200, 400, 600], ""),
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
        # 只移动一个观测点，前后间隔之比超过 2，最长间隔仍在 300 ms 以内。
        jitter = [
            (t + (period * 35 // 100 if t == step + period else 0), values, ref)
            for t, values, ref in rows
        ]
        result = tracking(binding, plan, jitter, left, right)
        assert result.status == "COMPLETE"
        (online_fact,) = result.facts
        (replay_event,) = calculate(plan, left, right, jitter)
        assert sampling(online_fact.detail.summary) == sampling(replay_event.detail)
        assert sampling(replay_event.detail)[1] == period * 1.35 / 1000
        assert replay_event.detail.sample_count == summary.sample_count
        # 去除足够多的样本，使两种频率均超过 300 ms。
        broken = [r for r in rows if not step < r[0] < step + 400_000]
        assert tracking(binding, plan, broken, left, right).status == "PARTIAL"
        with pytest.raises(ValueError):
            calculate(plan, left, right, broken)


def test_cadence_across_segment_boundary():
    from energy_evaluator.infrastructure.storage_scan import inspect_rows

    rows = [(t, {"actual": 1.0}, str(t)) for t in range(100, 601, 100)]
    assert inspect_rows(rows, 100, 601, 300, 0).status == "COMPLETE"
    assert inspect_rows(rows, 100, 601, 300, -200).status == "COMPLETE"
    assert inspect_rows(rows, 100, 601, 300, -201).reason == "SAMPLE_GAP"
    assert inspect_rows(rows, 100, 601, 99, 0).reason == "SAMPLE_GAP"


@pytest.mark.parametrize("late", [0, 50, 100])
@pytest.mark.parametrize("count", [219, 220, 221])
def test_step_window_uses_measured_edges(late, count):
    from energy_evaluator.application.use_cases.replay import (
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
    # 约 200 ms 的实测间隔在上限内。只反映实测数量与分布。
    (sparse,) = scan(broken).facts
    (replayed,) = calculate(plan, step, step + 1, broken)
    assert sparse.detail.summary.sample_count == replayed.detail.sample_count == count - 1
    median, maximum, p99 = sampling(sparse.detail.summary)
    assert 100 <= median < 101 and 200 <= maximum < 202 and p99 < maximum
    gap_rows = [row for row in rows if not 50 <= int(row[2]) <= 52]
    gap_report = scan(gap_rows)
    assert gap_report.reason == "WINDOW_GAP" and not gap_report.facts
    with pytest.raises(ValueError, match="历史时标不连续"):
        calculate(plan, step, step + 1, gap_rows)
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


def test_exact_observation_watermark_matches_half_open_replay(tmp_path):
    from energy_evaluator.application.use_cases.replay import bounds, calculate
    from energy_evaluator.infrastructure.storage_scan import tracking

    with closing(Ledger(tmp_path / "edge")) as ledger:
        _, binding = setup(ledger, Mock())
        step = 61_000_000
        plan = binding.plan
        start, _ = bounds(plan, step, step + 1)
        end = step + (plan.limits.observe_ms + plan.timing.late_ms) * 1000
        rows = [r for r in data((610,)) if start <= r[0] <= end]
        before = tracking(binding, plan, rows[:-1], step, step + 1)
        assert before.waiting_observation and not before.facts
        with pytest.raises(ValueError, match="缺少尾部数据"):
            calculate(plan, step, step + 1, rows[:-1])
        ready = tracking(binding, plan, rows, step, step + 1)
        assert not ready.waiting_observation and len(ready.facts) == 1
        (event,) = calculate(plan, step, step + 1, rows)
        assert event.detail.start_us == step


def test_expired_mid_minute_rechecks_only_when_due_after_restart(tmp_path):
    from dataclasses import replace

    path = tmp_path / "expired"
    history = Mock()
    now = 119_700_000
    for restart in (False, True):
        with closing(Ledger(path)) as ledger:
            scanner, binding = setup(ledger, history)
            plan = binding.plan
            binding = replace(
                binding, plan=replace(plan, timing=replace(plan.timing, effective_to_ms=119_600))
            )
            if not restart:
                history.measurements.return_value = [r for r in data((1195,)) if r[0] <= now]
                (job,) = scanner.schedule(binding, source, dev, now)
                scanner.run(job, now)
                assert page(ledger).segments[0].pending_count == 1
            assert not scanner.schedule(binding, source, dev, now + 1_000_000)
    with closing(Ledger(path)) as ledger:
        scanner, _ = setup(ledger, history)
        (retry,) = scanner.schedule(binding, source, dev, now + 2_000_000)
        scanner.run(retry, now + 2_000_000)
        assert not scanner.schedule(binding, source, dev, now + 31_999_999)
        (retry,) = scanner.schedule(binding, source, dev, now + 32_000_000)
        history.measurements.return_value = list(data((1195,)))
        scanner.run(retry, now + 32_000_000)
        assert page(ledger).segments[0].status == "COMPLETE"
        assert ledger.db.execute("SELECT count(*) FROM ee_event").fetchone()[0] == 1


def test_rechecked_minute_keeps_old_facts_but_reports_new_gap(tmp_path):
    history = Mock()
    with closing(Ledger(tmp_path / "repair")) as ledger:
        scanner, binding = setup(ledger, history)
        job = scanner.schedule(binding, source, dev, 121_000_000)[0]
        history.measurements.return_value = list(data((610,)))
        scanner.run(job, 121_000_000)
        original = ledger.db.execute("SELECT id FROM ee_event").fetchone()[0]
        history.measurements.return_value = list(data((610, 1050), missing=(900,)))
        job = scanner.schedule(binding, source, dev, 422_000_000)[-1]
        assert job.left == 60_000_000
        scanner.run(job, 422_000_000)
        segment = page(ledger).segments[0]
        assert segment.status == "PARTIAL" and segment.reason == "SAMPLE_GAP"
        assert not segment.HasField("event_count")
        ids = {row[0] for row in ledger.db.execute("SELECT id FROM ee_event")}
        assert len(ids) == 2 and original in ids
        history.measurements.return_value = list(data((610, 1050)))
        job = scanner.schedule(binding, source, dev, 453_000_000)[-1]
        assert job.left == 60_000_000
        scanner.run(job, 453_000_000)
        assert page(ledger).segments[0].status == "COMPLETE"
        assert {row[0] for row in ledger.db.execute("SELECT id FROM ee_event")} == ids


def test_missing_required_role_and_invalid_predecessor_do_not_prove_zero(tmp_path):
    from energy_evaluator.infrastructure.storage_scan import tracking

    with closing(Ledger(tmp_path / "roles")) as ledger:
        _, binding = setup(ledger, Mock())
        for stamp in (599, 620):
            rows = list(data())
            rows[stamp - 595][1].pop("wind")
            result = tracking(binding, binding.plan, rows, 60_000_000, 120_000_000)
            assert result.status != "COMPLETE"
            assert result.events is None


def test_frontier_progress_does_not_discard_same_round_repair(tmp_path):
    history = Mock()
    with closing(Ledger(tmp_path / "catchup")) as ledger:
        scanner, binding = setup(ledger, history)
        history.measurements.return_value = list(data(missing=(900,)))
        scanner.run(scanner.schedule(binding, source, dev, 121_000_000)[0], 121_000_000)
        assert page(ledger).segments[0].status == "PARTIAL"
        scanner.tasks.states["a"].changed_ms = 1
        history.measurements.return_value = list(data((610,)))
        jobs = scanner.schedule(binding, source, dev, 181_000_000)
        assert [j.left for j in jobs] == [120_000_000, 60_000_000]
        for job in jobs:
            scanner.run(job, 181_000_000)
        assert [s.status for s in page(ledger).segments] == ["COMPLETE", "COMPLETE"]
        assert ledger.db.execute("SELECT count(*) FROM ee_event").fetchone()[0] == 1


def test_interval_statistics_exact_ranks_and_empty_input():
    from energy_evaluator.domain.services.events import sampling_metrics

    assert all(m.value is None and m.quality == "unavailable" for m in sampling_metrics({}))
    for counts, expected in [
        ({"100000": 2, "98000": 1, "65000": 1, "135000": 1, "102000": 1}, [100, 135, 135]),
        ({"99999": 1, "100000": 1}, [99.9995, 100, 100]),
        ({"100000": 98, "125000": 1, "180000": 1}, [100, 180, 125]),
    ]:
        stats = sampling_metrics(counts)
        assert [m.value for m in stats] == expected
        assert all(m.unit == "ms" and m.quality == "good" and not m.verdict for m in stats)


def test_outage_backoff_survives_growing_minute_and_recovers(tmp_path):
    """右界每秒推进，失败窗口仍按持久化时间重试，新分钟不受阻。"""
    history = Mock()

    class Deadline(grpc.RpcError, grpc.Call):
        def code(self):
            return grpc.StatusCode.DEADLINE_EXCEEDED

    history.measurements.side_effect = Deadline()
    with closing(Ledger(tmp_path / "retry")) as ledger:
        scanner, binding = setup(ledger, history)
        now = 95_000_000
        job = scanner.schedule(binding, source, dev, now)[0]
        assert not scanner.run(job, now)
        (waiting,) = scanner.schedule(binding, source, dev, now + 1_000_000)
        assert waiting.deferred and not scanner.run(waiting, now + 1_000_000)
        history.measurements.assert_called_once()
        assert (
            ledger.db.execute("SELECT reason FROM ee_coverage").fetchone()[0] == "DEADLINE_EXCEEDED"
        )
        history.measurements.side_effect = None
        history.measurements.return_value = list(data())
        retry = scanner.schedule(binding, source, dev, now + 30_000_000)[0]
        assert retry.left == job.left and retry.right == 120_000_000
        assert scanner.run(retry, now + 30_000_000)
        assert scanner.schedule(binding, source, dev, now + 31_000_000)[0].left == retry.right


def test_late_leading_gap_recomputes_identical_online_fact(tmp_path) -> None:
    """首两秒迟到，等到退避结束后自动修复同一窗口并与历史逐项一致。"""
    from energy_evaluator.application.use_cases.replay import bounds, calculate
    from energy_evaluator.infrastructure.adapters.outbound.ledger import Fact

    with closing(Ledger(tmp_path / "late")) as ledger:
        history = Mock()
        scan, binding = setup(ledger, history)
        rows = list(data((650,)))
        for tick, lower in [(151_000_000, 62_000_000), (182_000_000, 0)]:
            jobs = scan.schedule(binding, source, dev, tick)
            job = next(j for j in jobs if j.left == 60_000_000)
            history.measurements.return_value = [r for r in rows if r[0] >= lower]
            report = job.query(history, tick)
            scan.save(job, report, tick)
            if lower:
                assert report.status == "PARTIAL" and report.reason == "LEADING_GAP"
                assert report.samples == 580
            else:
                assert report.status == "COMPLETE" and report.samples == 600
                first, last = bounds(binding.plan, job.left, job.right)
                replay = calculate(
                    binding.plan, job.left, job.right, [r for r in rows if first <= r[0] <= last]
                )
                assert len(report.facts) == len(replay) == 1
                online = report.facts[0]
                assert online == Fact.from_event(online.snapshot, replay[0])
                assert (
                    ledger.db.execute(
                        "SELECT count(*) FROM ee_event WHERE source='ONLINE'"
                    ).fetchone()[0]
                    == 1
                )
