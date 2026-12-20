"""用真实 gRPC 验证身份、复核、任务回执及无 Storage 的降级边界。"""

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
