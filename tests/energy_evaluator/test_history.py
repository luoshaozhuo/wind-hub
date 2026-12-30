"""以 gRPC 历史服务测试替身验证分页取证、回执丢失和分段覆盖及试算隔离。"""

import asyncio
from contextlib import closing
from pathlib import Path

import grpc
import pytest

from contracts import configuration_pb2 as config
from contracts import energy_evaluator_pb2 as pb
from contracts import storage_service_pb2 as storage
from core.infrastructure.runtime_config import CurrentRuntimeConfig, RuntimeBootstrap
from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.inbound.rpc import Access
from energy_evaluator.infrastructure.adapters.outbound.history import History
from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError, Ledger
from energy_evaluator.infrastructure.bindings import prepare
from energy_evaluator.infrastructure.replay import Replays
from energy_evaluator.infrastructure.service import Prepared, Service
from tests.energy_evaluator.plans import POINTS, setup_config

pytestmark = pytest.mark.module


@pytest.mark.asyncio
async def test_history_replay(tmp_path: Path) -> None:
    token = "x" * 32

    failure = ""
    pages: list[str] = []

    class Source:
        async def QuerySamples(self, request, context):  # noqa: N802
            assert dict(context.invocation_metadata())["authorization"] == "Bearer " + token
            selector = request.filter
            assert selector.data_level == storage.STORAGE_DATA_LEVEL_BUSINESS
            assert selector.wind_farm_id == "farm"
            assert selector.device_ids == ["wtg_001"]
            pages.append(request.page_token)
            if failure == "outage":
                await context.abort(grpc.StatusCode.UNAVAILABLE, "offline")
            if failure == "empty":
                return storage.QuerySamplesResponse(complete=False, next_page_token="later")
            result = storage.QuerySamplesResponse(
                complete=bool(request.page_token),
                next_page_token="" if request.page_token else "next",
            )
            if failure == "cycle" and request.page_token:
                result.complete = False
                result.next_page_token = "next"
            group = result.groups.add(
                wind_farm_id="farm",
                device_id="wtg_001",
                device_type="wind_turbine",
                data_level=storage.STORAGE_DATA_LEVEL_BUSINESS,
                point_table_id=selector.point_table_id,
                schema_fingerprint="pinned",
            )
            for name, (business, unit) in POINTS.items():
                group.columns.add(point_id=name, business_point_id=business, unit=unit)
            prefix = failure in {"prefix", "no-baseline"} and selector.start_time.ToSeconds() < 60
            stop = 22 if failure == "prefix" and not prefix else 19
            for i in range(4, stop) if request.page_token else range(4):
                item = group.rows.add(quality=b"\x15")
                if failure == "quality" and i == 6:
                    item.quality = b"\x11"
                item.sample_time.FromMilliseconds(
                    selector.start_time.ToMilliseconds() + i * 100 + (300 if prefix else 0)
                )
                step = 1 if failure == "no-baseline" else 3
                for value in (10 if i < step else 20, 10 if i < 5 else 20, 10):
                    item.values.add(value_i64=value)
            return result

    provider = grpc.aio.server()
    handler = grpc.unary_unary_rpc_method_handler(
        Source().QuerySamples,
        request_deserializer=storage.QuerySamplesRequest.FromString,
        response_serializer=storage.QuerySamplesResponse.SerializeToString,
    )
    provider.add_generic_rpc_handlers(
        (
            grpc.method_handlers_generic_handler(
                storage.DESCRIPTOR.services_by_name["StorageService"].full_name,
                {"QuerySamples": handler},
            ),
        )
    )
    port = provider.add_insecure_port("127.0.0.1:0")
    await provider.start()
    try:
        dto = setup_config()
        del dto.tasks[1]

        dto.bases[0].options.source_ref = "basis"
        device = DeviceSource(
            "collector",
            frozenset({"task"}),
            "dev_" + "b" * 64,
            "pt_" + "a" * 64,
            "wind_turbine",
            POINTS,
            "k",
        )
        feeds = prepare(dto, {"k": {"wtg_001": device}}, "test")
        feed = feeds[("farm", "k")]
        envelope = config.ServiceRuntimeConfigResponse(energy_evaluator=dto)
        with closing(Ledger(tmp_path / "ee.db")) as ledger:
            service = Service(
                RuntimeBootstrap("ee", "configuration:50051"),
                CurrentRuntimeConfig("h", envelope),
                Prepared(dto, feeds, "h"),
                ledger,
                "test",
                (),
            )
            try:
                from energy_evaluator.infrastructure.storage_scan import Scanner

                scanner = Scanner(service.tasks, History(f"127.0.0.1:{port}", token), "h")
                scanner.started = 60000000
                job = scanner.schedule(feed.plans["a", "wtg_001"], device, "wtg_001", 61300000)[0]
                assert await asyncio.to_thread(scanner.run, job, 62000000)
                old = ledger.db.execute("SELECT id FROM ee_event").fetchone()[0]
                detail = ledger.detail("farm", old)
                before = tuple(ledger.db.execute("SELECT * FROM ee_coverage").fetchone())
                access = Access(
                    Grant("actor", "farm", frozenset({("DEVICE", "wtg_001")})),
                    frozenset({"StartReplay", "DeleteResults"}),
                )
                req = pb.RangeRequest(
                    task_id="a",
                    scope=pb.Scope(
                        farm_id="farm",
                        target_ids=["wtg_001"],
                        target_scope="DEVICE",
                        window=detail.summary.window,
                    ),
                )
                start = req.scope.window.start.ToMicroseconds()
                req.scope.window.end.FromMicroseconds(start + 800000)
                with closing(Replays(service, History(f"127.0.0.1:{port}", token))) as replay:

                    async def run(label, method="StartReplay"):
                        req.request_id = label
                        receipt = replay.submit(method, req, access, lambda: None)
                        assert replay.submit(method, req, access, lambda: None).key == receipt.key
                        for _ in range(500):
                            op = replay.get(receipt.key, access)
                            if op.state not in ("RUNNING", "QUEUED", "PAUSED"):
                                return op
                            await asyncio.sleep(0.02)
                        pytest.fail("操作超时")

                    failure = "quality"
                    failed = await run(failure)
                    assert failed.state == "FAILED"
                    assert all(
                        key in failed.reason
                        for key in (
                            "segment=1/",
                            "target=",
                            "range_us=",
                            "at_us=",
                            "valid_rows=6",
                            "invalid=",
                        )
                    )
                    assert ledger.detail("farm", old) == detail
                    for failure in ("outage", "empty", "cycle"):
                        assert (await run(failure)).state == "FAILED"
                        assert ledger.detail("farm", old) == detail
                    failure = ""
                    with ledger.publishing():
                        req.request_id = "pause"
                        paused = replay.submit("StartReplay", req, access, lambda: None)
                        for _ in range(100):
                            if replay.get(paused.key, access).state == "PAUSED":
                                break
                            await asyncio.sleep(0.02)
                        assert replay.get(paused.key, access).state == "PAUSED"
                        waiting = []
                        for i in range(10):
                            req.request_id = f"waiting-{i}"
                            queued = replay.submit("DeleteResults", req, access, lambda: None)
                            assert replay.get(queued.key, access).queue_position == i + 1
                            waiting.append(queued)
                        req.request_id = "overflow"
                        with pytest.raises(OverflowError):
                            replay.submit("DeleteResults", req, access, lambda: None)
                        for operation in [*waiting, paused]:
                            assert (
                                replay.get(operation.key, access, cancel=True).state == "CANCELLED"
                            )
                        assert ledger.detail("farm", old) == detail

                    req.persist = False
                    op = await run("preview")
                    assert op.state == "COMPLETED" and op.preview, op
                    assert op.preview[0].source == "PREVIEW" and op.preview[0].sample_count
                    assert op.preview[0].algorithm_hash == detail.summary.algorithm_hash
                    assert not op.preview[0].key.result_id
                    assert ledger.detail("farm", old) == detail
                    # 同一批原始样本，扩大左界后窗首缺前驱，事件自身证据不变。
                    failure = "prefix"
                    req.scope.window.start.FromMicroseconds(start - 300000)
                    partial = await run("wide")
                    assert partial.state == "PARTIAL", partial
                    assert "MISSING_PREDECESSOR" in partial.reason
                    assert partial.completed_segments == partial.written == partial.removed == 0
                    assert len(partial.preview) == 1
                    assert partial.preview[0].window == op.preview[0].window
                    assert partial.preview[0].metrics == op.preview[0].metrics
                    assert partial.preview[0].sample_count == op.preview[0].sample_count
                    assert partial.preview[0].original_verdict == op.preview[0].original_verdict
                    assert not partial.preview[0].key.result_id
                    assert partial.preview[0].source == "PREVIEW"
                    req.scope.window.end.FromMicroseconds(start + 60800000)
                    multi = await run("wide-two-segments")
                    assert multi.state == "PARTIAL" and "segment=1/2" in multi.reason, multi.reason
                    assert multi.completed_segments == 1 and multi.total_segments == 2
                    assert len(multi.preview) == 2
                    assert [item.window.start.ToMicroseconds() for item in multi.preview] == [
                        start,
                        start + 59700000,
                    ]
                    req.scope.window.end.FromMicroseconds(start + 800000)
                    failure = "no-baseline"
                    insufficient = await run("missing-event-baseline")
                    assert insufficient.state == "FAILED" and not insufficient.preview
                    assert "MISSING_PREDECESSOR" in insufficient.reason
                    failure = "prefix"
                    req.persist = True
                    blocked = await run("wide-persist")
                    assert blocked.state == "FAILED" and "缺少前置数据" in blocked.reason
                    assert ledger.detail("farm", old) == detail
                    failure = ""
                    req.scope.window.start.FromMicroseconds(start)
                    req.ClearField("persist")
                    op = await run("delete", "DeleteResults")
                    assert op.removed == 1 and op.state == "COMPLETED", op
                    with pytest.raises(KeyError):
                        ledger.detail("farm", old)
                    op = await run("restore")
                    assert op.state == "COMPLETED" and op.written == 1, op
                    new = ledger.db.execute("SELECT id FROM ee_event").fetchone()[0]
                    first = ledger.detail("farm", new)
                    op = await run("repeat")
                    assert op.removed == op.written == 1
                    other = ledger.db.execute("SELECT id FROM ee_event").fetchone()[0]
                    second = ledger.detail("farm", other)
                    assert new != other and first.summary.event_id == second.summary.event_id
                    assert (
                        first.summary.metrics == second.summary.metrics
                        and first.evidence_refs == second.evidence_refs
                    )
                    assert (
                        first.summary.original_verdict == second.summary.original_verdict == "PASS"
                    )
                    assert before == tuple(
                        ledger.db.execute("SELECT * FROM ee_coverage").fetchone()
                    )
                    req.scope.window.end.FromMicroseconds(start + 700000)
                    with pytest.raises(ConflictError):
                        replay.submit("StartReplay", req, access, lambda: None)
            finally:
                service.stopping = True
    finally:
        await provider.stop(0)


@pytest.mark.parametrize(
    "missing",
    [
        "",
        "coverage",
        "dispatch",
        "revision",
        "ambiguous",
        "foreign",
        "wrong_dispatch_revision",
        "no_predecessor",
        "at_predecessor",
        "before_output",
        "ordinary",
        "split_roles",
        "partial_trial",
        "partial_round",
        "conflicting_trial",
        "conflicting_cycle",
        "conflicting_round",
    ],
)
def test_archived_control_requires_unique_evidence(
    missing: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    from contracts import energy_evaluator_config_pb2 as cfg
    from contracts import storage_service_pb2_grpc as wire
    from energy_evaluator.infrastructure.adapters.outbound.ledger import Fact, Snapshot

    task = cfg.EvaluationTask(id="t", rule_id="r")
    task.options.signal_bindings.add(device_id="d", role="target", unit="watt")
    snapshot = Snapshot(cfg.Basis(farm_id="f"), cfg.Rule(), task, "v1")
    fact = Fact(snapshot, "trigger", pb.EventDetail(), 500000)
    summary = fact.detail.summary
    summary.key.farm_id = "f"
    summary.target_scope = "DEVICE"
    summary.target_id = "d"
    summary.event_type = "tracking"
    summary.window.start.FromMilliseconds(500)
    summary.window.end.FromMilliseconds(1500)
    rows = []
    for seq, stage in enumerate(["output", "dispatch"], 1):
        if stage == missing:
            continue
        row = storage.ControlRecord(
            farm_id="other" if missing == "foreign" else "f",
            device_id="d",
            instance_id="producer",
            seq=seq,
            signal_id="p",
            stage=stage,
            config_hash="old" if missing == "revision" else "rev",
            source_ns=(300 + seq * 70) * 1_000_000,
            request_id="request",
            command_id="command",
            cycle_id="cycle",
            unit="kW",
            quality="GOOD",
            trial_id="trial",
            round_no=1,
        )
        if stage == "dispatch":
            if missing == "conflicting_trial":
                row.trial_id = "another"
            if missing == "conflicting_cycle":
                row.cycle_id = "another"
            if missing == "conflicting_round":
                row.round_no = 2
        if missing == "partial_trial":
            row.ClearField("round_no")
        if missing == "partial_round":
            row.ClearField("trial_id")
        if missing == "split_roles" and stage != "output":
            row.instance_id = "commander"
            row.ClearField("trial_id")
            row.ClearField("round_no")
            row.ClearField("cycle_id")
        if missing == "ordinary":
            row.ClearField("trial_id")
            row.ClearField("round_no")
        if stage == "dispatch" and missing == "wrong_dispatch_revision":
            row.config_hash = "old"
        if stage == "dispatch" and missing == "before_output":
            row.source_ns = 360000000
        rows.append(row)
        if missing == "ambiguous" and stage == "dispatch":
            rows.append(row)
    stub = Mock()
    stub.QueryControl.side_effect = [
        storage.TracePage(records=rows[:1], next_cursor="more"),
        storage.TracePage(records=rows[1:]),
    ]
    coverage = storage.CoveragePage()
    if missing != "coverage":
        coverage.items.add(
            signal_id="p", config_hash="rev", good=3, first_ns=370000000, last_ns=510000000
        )
    stub.QueryCoverage.return_value = coverage
    monkeypatch.setattr(wire, "StorageServiceStub", lambda _: stub)
    reader = History("127.0.0.1:51110", "x" * 32, control=True)
    if missing == "foreign":
        with pytest.raises(ValueError, match="越界"):
            reader.attach_control(fact, "rev", 0, 400000)
        return
    previous = (
        None if missing == "no_predecessor" else 440000 if missing == "at_predecessor" else 400000
    )
    reader.attach_control(fact, "rev", 0, previous)
    if missing == "ordinary":
        assert not summary.trial_id and list(fact.detail.command_ids) == ["command"]
        stub.QueryCoverage.assert_called_once()
    elif missing and missing != "split_roles":
        assert not summary.trial_id and not fact.detail.command_ids
        assert fact.detail.timing_evidence[0].quality == "unavailable"
    else:
        assert summary.trial_id == "trial" and list(fact.detail.command_ids) == ["command"]
        assert fact.detail.timing_evidence[0].value == 60
        assert stub.QueryControl.call_count == 2
        stub.QueryCoverage.assert_called_once()
