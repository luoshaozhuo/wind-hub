"""用真实 gRPC 验证身份、复核、任务回执及无 Storage 的降级边界。"""

import sqlite3
from contextlib import closing
from pathlib import Path

import grpc
import pytest

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as pb
from contracts import energy_evaluator_pb2_grpc as wire
from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.infrastructure.adapters.inbound.rpc import Access, EvaluationRpc
from energy_evaluator.infrastructure.adapters.inbound.tasks import Tasks
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger
from tests.energy_evaluator.test_queries import populate

pytestmark = pytest.mark.module


@pytest.mark.asyncio
async def test_live_tasks_and_evidence(tmp_path: Path) -> None:
    config = cfg.EnergyEvaluatorServiceConfig(service_id="ee", farm_id="f", enabled=True)
    task = config.tasks.add(id="t", service_id="ee", enabled=True, start_on_boot=True)
    task.options.target_scope = "device"
    task.options.target_ids.extend(["a", "b"])
    token = "q" * 32
    metadata = (("authorization", "Bearer " + token),)
    grant = Grant("operator", "f", frozenset({("DEVICE", "a"), ("DEVICE", "b")}))
    methods = frozenset(
        m.name for m in pb.DESCRIPTOR.services_by_name["EnergyEvaluatorService"].methods
    )
    roles = {token: Access(grant, methods, frozenset({"approved"}))}
    sealed = []
    with closing(Ledger(tmp_path / "ee.sqlite")) as ledger:
        populate(ledger)
        tasks = Tasks(ledger, config, lambda _, t: sealed.append(t))
        tasks.ready = True
        server = grpc.aio.server()
        wire.add_EnergyEvaluatorServiceServicer_to_server(EvaluationRpc(tasks, roles), server)
        port = server.add_insecure_port("127.0.0.1:0")
        await server.start()
        try:
            async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
                stub = wire.EnergyEvaluatorServiceStub(channel)
                key = pb.TaskKey(farm_id="f", task_id="t")
                with pytest.raises(grpc.aio.AioRpcError) as denied:
                    await stub.GetTaskState(key)
                assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
                assert (await stub.GetTaskState(key, metadata=metadata)).state == "WAITING"
                action = pb.TaskAction(key=key, request_id="one")
                with pytest.raises(grpc.aio.AioRpcError) as invalid:
                    await stub.SetTaskState(action, metadata=metadata)
                assert invalid.value.code() == grpc.StatusCode.INVALID_ARGUMENT
                action.start = False
                stopped = await stub.SetTaskState(action, metadata=metadata)
                assert stopped.state == "STOPPED" and not stopped.requested
                tasks.reload(config)
                assert (await stub.GetTaskState(key, metadata=metadata)) == stopped
                assert (await stub.SetTaskState(action, metadata=metadata)) == stopped
                assert sealed == ["t"]
                action.start = True
                with pytest.raises(grpc.aio.AioRpcError) as conflict:
                    await stub.SetTaskState(action, metadata=metadata)
                assert conflict.value.code() == grpc.StatusCode.ABORTED
                scope = pb.Scope(farm_id="f", target_scope="DEVICE", target_ids=["a"])
                scope.window.start.FromMilliseconds(0)
                scope.window.end.FromMilliseconds(10)
                page = await stub.ListEvents(pb.EventQuery(scope=scope), metadata=metadata)
                assert page.total == 3
                event = page.items[0].key
                review = pb.ReviewRequest(
                    key=event,
                    verdict="EXEMPT",
                    request_id="r",
                    opinion="approved",
                    evidence_refs=["unknown"],
                )
                with pytest.raises(grpc.aio.AioRpcError) as invalid_ref:
                    await stub.ReviewEvent(review, metadata=metadata)
                assert invalid_ref.value.code() == grpc.StatusCode.PERMISSION_DENIED
                review.evidence_refs[:] = ["approved"]
                reply = await stub.ReviewEvent(review, metadata=metadata)
                assert reply.actor_id == "operator"
                assert await stub.ReviewEvent(review, metadata=metadata) == reply
                with closing(sqlite3.connect(tmp_path / "ee.sqlite")) as reader:
                    records = reader.execute(
                        "SELECT actor, farm_id, request_id, reply FROM ee_request "
                        "WHERE method='ReviewEvent'"
                    ).fetchall()
                    assert records == [
                        ("operator", "f", "r", reply.SerializeToString(deterministic=True))
                    ]
                    rows = reader.execute(
                        "SELECT id, actor, decision, request FROM ee_review"
                    ).fetchall()
                    assert rows == [
                        (
                            reply.review_id,
                            "operator",
                            "EXEMPT",
                            review.SerializeToString(deterministic=True),
                        )
                    ]
                assert (await stub.GetEvent(event, metadata=metadata)).reviews[0] == reply
                stats = await stub.GetStatistics(
                    pb.StatisticsQuery(scope=scope, group_by="ALL"), metadata=metadata
                )
                assert stats.buckets[0].exempt == 1
                with pytest.raises(grpc.aio.AioRpcError) as unavailable:
                    await stub.StartReplay(pb.ReplayRequest(scope=scope), metadata=metadata)
                assert unavailable.value.code() == grpc.StatusCode.FAILED_PRECONDITION
        finally:
            await server.stop(0)


@pytest.mark.functional
@pytest.mark.asyncio
async def test_generation_abort_and_adjacent_basis() -> None:
    from energy_evaluator.application.use_cases.lifecycle import activate_generation
    from evaluation_rules import register_interval

    spans: list[tuple[int, int]] = []
    register_interval(spans, 0, 10)
    register_interval(spans, 10, None)
    with pytest.raises(ValueError, match="overlapping"):
        register_interval(spans, 9, 11)
    source = ("a", "t")
    live = {source: "v1"}

    async def reject(affected: set[str]) -> None:
        assert affected == {"task"}
        raise RuntimeError("seal failed")

    with pytest.raises(RuntimeError, match="seal failed"):
        await activate_generation(
            live,
            {source: "v2"},
            live,
            lambda version: ("wtg", {("task", "wtg"): version}),
            lambda _: "",
            reject,
            live.update,
        )
    assert live == {source: "v1"}


@pytest.mark.asyncio
@pytest.mark.safety
async def test_revoked_inflight_query_and_cross_farm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """在实际查询结束、回送结果之前撤权，检查迟到响应和后续操作。"""
    import asyncio
    from threading import Event

    config = cfg.EnergyEvaluatorServiceConfig(service_id="ee", farm_id="f", enabled=True)
    task = config.tasks.add(id="t", service_id="ee", enabled=True, start_on_boot=True)
    task.options.target_scope = "device"
    task.options.target_ids.append("a")
    token = "s" * 32
    metadata = (("authorization", "Bearer " + token),)
    grant = Grant("viewer", "f", frozenset({("DEVICE", "a")}))
    roles = {token: Access(grant, frozenset({"ListEvents", "SetTaskState", "ReviewEvent"}))}
    entered, release = Event(), Event()
    with closing(Ledger(tmp_path / "access.db")) as ledger:
        populate(ledger)
        tasks = Tasks(ledger, config, lambda *_: pytest.fail("unexpected task transition"))
        tasks.ready = True
        service = EvaluationRpc(tasks, roles)
        original = service.queries.page

        def hold(request: pb.EventQuery, identity: Grant) -> pb.EventPage:
            reply = original(request, identity)
            entered.set()
            assert release.wait(5)
            return reply

        monkeypatch.setattr(service.queries, "page", hold)
        server = grpc.aio.server()
        wire.add_EnergyEvaluatorServiceServicer_to_server(service, server)
        port = server.add_insecure_port("127.0.0.1:0")
        await server.start()
        try:
            async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
                stub = wire.EnergyEvaluatorServiceStub(channel)
                scope = pb.Scope(farm_id="other", target_scope="DEVICE", target_ids=["a"])
                scope.window.start.FromMilliseconds(0)
                scope.window.end.FromMilliseconds(10)
                before = ledger.db.total_changes
                for farm, target in (("other", "a"), ("f", "b")):
                    scope.farm_id = farm
                    scope.target_ids[:] = [target]
                    with pytest.raises(grpc.aio.AioRpcError) as denied:
                        await stub.ListEvents(
                            pb.EventQuery(scope=scope), metadata=metadata, timeout=3
                        )
                    assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
                scope.target_ids[:] = ["a"]
                query = stub.ListEvents(pb.EventQuery(scope=scope), metadata=metadata, timeout=8)
                assert await asyncio.to_thread(entered.wait, 3)
                roles.clear()
                release.set()
                with pytest.raises(grpc.aio.AioRpcError) as denied:
                    await query
                assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
                req = pb.TaskAction(
                    key=pb.TaskKey(farm_id="f", task_id="t"), request_id="deny", start=True
                )
                with pytest.raises(grpc.aio.AioRpcError) as denied:
                    await stub.SetTaskState(req, metadata=metadata, timeout=3)
                assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
                assert ledger.db.total_changes == before
        finally:
            release.set()
            await server.stop(0)


@pytest.mark.asyncio
async def test_version_boundary_reload_and_trace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """热加载只替换完整候选。两个版本各封存一项并从查询端反查输入关联。"""
    import json
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock

    from contracts import configuration_pb2 as config
    from core.infrastructure.runtime_config import CurrentRuntimeConfig, RuntimeBootstrap
    from energy_evaluator.infrastructure import service as runtime
    from energy_evaluator.infrastructure.adapters.outbound.queries import Queries
    from energy_evaluator.infrastructure.ingestion import prepare
    from tests.energy_evaluator.test_capacity import equipment, payload

    base = datetime(2026, 1, 1, tzinfo=UTC)
    start = int(base.timestamp()) * 1000
    at = start + 3000
    dto, feed = equipment(1, "test")
    dto.sources[0].bootstrap_servers.append("localhost:9092")
    dto.bases[0].document_key = "contract"
    dto.bases[0].effective_from_ms = start
    dto.bases[0].effective_to_ms = at
    second = dto.bases.add()
    second.CopyFrom(dto.bases[0])
    second.id, second.version = "next", "v2"
    second.effective_from_ms = at
    second.ClearField("effective_to_ms")
    dto.rules[1].clause_id = dto.rules[0].clause_id
    dto.rules[1].basis_id = "next"
    new_task = dto.tasks.add()
    new_task.CopyFrom(dto.tasks[0])
    new_task.id, new_task.rule_id = "next", "r2"

    def source(revision: str) -> CurrentRuntimeConfig:
        return CurrentRuntimeConfig(
            revision, config.ServiceRuntimeConfigResponse(energy_evaluator=dto)
        )

    inputs = {"k": feed.devices}
    initial = source("first")
    active = initial.config.energy_evaluator
    first = runtime.Prepared(active, prepare(active, inputs, "test"), "first")
    monkeypatch.setattr(runtime, "resolve_sources", AsyncMock(return_value=inputs))
    fetch = AsyncMock()
    monkeypatch.setattr(runtime, "get_runtime_config", fetch)
    with closing(Ledger(tmp_path / "versions.db")) as ledger:
        service = runtime.Service(
            RuntimeBootstrap("ee", "config:50051"), initial, first, ledger, "test", ()
        )
        consumer = service.consumers["c", "test"]
        recorded = {}

        def run(left: int, right: int) -> None:
            for i in range(left, right):
                raw = payload("wtg_001", i, base)
                recorded[i] = json.loads(raw)["record_id"]
                service.ingestion.consume(consumer.feed, 0, i, b"farm:wtg_001", raw)

        try:
            run(0, 30)
            old = ledger.db.execute("SELECT id FROM ee_event").fetchone()[0]
            saved = ledger.detail("farm", old)

            def persisted():
                return (
                    [
                        tuple(row)
                        for row in ledger.db.execute(
                            "SELECT * FROM ee_checkpoint ORDER BY source, partition_id"
                        )
                    ],
                    [
                        tuple(row)
                        for row in ledger.db.execute("SELECT * FROM ee_pending ORDER BY rowid")
                    ],
                    ledger.detail("farm", old),
                )

            before = persisted()
            assert before[0]
            second.effective_from_ms = at - 1
            fetch.return_value = source("overlap")
            rejection = await service.manager.reload()
            assert rejection.result == "FAILED" and "overlap" in rejection.message
            assert persisted() == before
            second.effective_from_ms = at
            new_task.options.signal_bindings[0].unit = "MW"
            fetch.return_value = source("unit")
            assert (await service.manager.reload()).result == "FAILED"
            assert (
                service.manager.current.resource is first
                and consumer.feed is first.feeds["c", "test"]
            )
            assert service.ingestion.config_hash == "first"
            assert persisted() == before
            new_task.options.signal_bindings[0].unit = "kW"
            dto.rules[1].options.thresholds.predicate.threshold.number = 0.3
            fetch.return_value = source("corrected")
            assert (await service.manager.reload()).result == "APPLIED"
            run(30, 49)
            query = Queries(ledger)
            grant = Grant("audit", "farm", frozenset({("DEVICE", "wtg_001")}))
            scope = pb.Scope(farm_id="farm", target_scope="DEVICE", target_ids=["wtg_001"])
            scope.window.start.FromMilliseconds(start)
            scope.window.end.FromMilliseconds(start + 5000)
            page = query.page(pb.EventQuery(scope=scope), grant)
            assert page.total == 2
            assert ledger.detail("farm", old) == saved
            for event in page.items:
                detail = query.detail(event.key, grant)
                cycle = (event.window.start.ToMilliseconds() - start) // 100
                assert cycle in {20, 40}
                assert (event.rule_id, event.basis_version, detail.config_hash) == (
                    ("r", "v1", "first") if cycle == 20 else ("r2", "v2", "corrected")
                )
                assert detail.algorithm_version == "1" and detail.clause_id == "first"
                assert list(detail.evidence_refs) == [
                    recorded[i] for i in range(cycle - 2, cycle + 6)
                ]
                assert event.metrics and all(m.quality for m in event.metrics)
                assert event.original_verdict == "PASS"
        finally:
            await consumer.client.stop()


@pytest.mark.asyncio
@pytest.mark.safety
async def test_execution_feed_has_only_observation_calls() -> None:
    """对 EM 读链的所有实际 RPC 计数，未注册的控制调用也进入计数。"""
    import asyncio
    from contextlib import suppress

    from contracts import common_pb2 as common
    from energy_evaluator.infrastructure.adapters.outbound.execution import ExecutionFeed

    seen: list[str] = []
    entered = asyncio.Event()

    class Audit(grpc.aio.ServerInterceptor):
        async def intercept_service(self, continuation, handler_call_details):
            seen.append(handler_call_details.method)
            return await continuation(handler_call_details)

    class Evidence:
        async def GetServiceInfo(self, request, context):  # noqa: N802
            return common.GetServiceInfoResponse(
                service_id="em",
                process_role="energy_manager",
                runtime_instance_id="one",
                contract_version="1",
            )

        async def Watch(self, request, context):  # noqa: N802
            assert request.topic == "energy_manager.control_execution"
            entered.set()
            await asyncio.Event().wait()
            yield common.WatchFrame()

    server = grpc.aio.server(interceptors=(Audit(),))
    source = Evidence()
    server.add_generic_rpc_handlers(
        (
            grpc.method_handlers_generic_handler(
                common.DESCRIPTOR.services_by_name["CommonService"].full_name,
                {
                    "GetServiceInfo": grpc.unary_unary_rpc_method_handler(
                        source.GetServiceInfo,
                        request_deserializer=common.Empty.FromString,
                        response_serializer=common.GetServiceInfoResponse.SerializeToString,
                    ),
                    "Watch": grpc.unary_stream_rpc_method_handler(
                        source.Watch,
                        request_deserializer=common.WatchRequest.FromString,
                        response_serializer=common.WatchFrame.SerializeToString,
                    ),
                },
            ),
        )
    )
    addr = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    await server.start()
    observer = ExecutionFeed(addr, "e" * 32, "em", "farm", 10)
    runner = asyncio.create_task(observer.observe(lambda reason: pytest.fail(reason)))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert seen == [
            "/windhub.common.v1.CommonService/GetServiceInfo",
            "/windhub.common.v1.CommonService/Watch",
        ]
    finally:
        runner.cancel()
        with suppress(asyncio.CancelledError):
            await runner
        await server.stop(0)
