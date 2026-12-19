"""经回环连接核对新增调用的路径、序列化和分块顺序，不执行现场操作。"""

from concurrent.futures import ThreadPoolExecutor
from types import ModuleType

import grpc
import pytest
from google.protobuf.message import Message

from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as cmd_rpc
from contracts import configuration_pb2 as config
from contracts import energy_evaluator_config_pb2 as ee_config
from contracts import energy_evaluator_pb2 as ee
from contracts import energy_evaluator_pb2_grpc as ee_rpc
from contracts import energy_manager_pb2 as em
from contracts import energy_manager_pb2_grpc as em_rpc
from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as storage_rpc

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


def test_extension_round_trips() -> None:
    """同名任务方法由不同服务处理，零值、显式停止和缺测不能混淆。"""
    scope = ee.Scope(farm_id="farm", target_scope="DEVICE", target_ids=["wtg"])
    key = ee.EventKey(farm_id="farm", result_id="result")
    task = ee.TaskKey(farm_id="farm", task_id="eval")
    replay = ee.ReplayStatus(key=ee.ReplayKey(farm_id="farm", batch_id="batch"), state="queued")
    trial = em.TrialStatus(trial_id="trial", start_request_id="start", phase="waiting")
    trace = storage.TraceQuery(farm_id="farm", device_id="wtg", from_ns=2**55, to_ns=2**55 + 10)
    record = storage.ControlRecord(
        farm_id="farm",
        device_id="wtg",
        source_ns=0,
        received_ns=2**55,
        seq=1,
        value=storage.StorageValue(value_bool=False),
    )

    replies: list[tuple[ModuleType, str, dict[str, tuple[Message, Message | list[Message]]]]] = [
        (
            ee_rpc,
            "EnergyEvaluatorService",
            {
                "ListEvents": (
                    ee.EventQuery(scope=scope, page_size=1),
                    ee.EventPage(snapshot="s", items=[ee.EventSummary(key=key, round_index=0)]),
                ),
                "GetEvent": (
                    key,
                    ee.EventDetail(
                        estimated_amount_decimal="0.00",
                        timing_evidence=[ee.Measurement(value=0, threshold=0)],
                    ),
                ),
                "GetStatistics": (
                    ee.StatisticsQuery(scope=scope, group_by="day"),
                    ee.Statistics(buckets=[ee.Bucket(incomplete=1)]),
                ),
                "StartReplay": (ee.ReplayRequest(request_id="r", scope=scope), replay),
                "GetReplay": (ee.ReplayKey(farm_id="farm", start_request_id="r"), replay),
                "ReviewEvent": (
                    ee.ReviewRequest(
                        key=key, request_id="rev", expected_selected_result_id="result"
                    ),
                    ee.ReviewRecord(review_id="review"),
                ),
                "SetTaskState": (
                    ee.TaskAction(key=task, start=False, request_id="stop"),
                    ee.TaskState(key=task, state="stopped"),
                ),
                "GetTaskState": (task, ee.TaskState(key=task, missing_dependencies=["broker"])),
            },
        ),
        (
            cmd_rpc,
            "CommanderService",
            {
                "SetTaskState": (
                    cmd.CommandTaskAction(
                        task_id="cmd", running=False, request_id="stop", config_hash="a" * 64
                    ),
                    cmd.CommandTaskState(task_id="cmd", actual="stopped"),
                ),
                "GetTaskState": (
                    cmd.CommandTaskKey(task_id="cmd"),
                    cmd.CommandTaskState(task_id="cmd", pending=2),
                ),
            },
        ),
        (
            em_rpc,
            "EnergyManagerService",
            {
                "StartTrial": (
                    em.TrialStart(request_id="start", farm_id="farm", confirmed_device_ids=["wtg"]),
                    trial,
                ),
                "GetTrial": (em.TrialLookup(farm_id="farm", start_request_id="start"), trial),
                "AbortTrial": (
                    em.TrialAbort(request_id="abort", farm_id="farm", trial_id="trial"),
                    em.TrialStatus(phase="aborted"),
                ),
                "ListTrialRounds": (
                    em.TrialPageRequest(farm_id="farm", trial_id="trial"),
                    em.TrialPage(rounds=[em.RoundDetail(status=trial, cycle_ids=["cycle"])]),
                ),
            },
        ),
        (
            storage_rpc,
            "StorageService",
            {
                "AppendControl": (
                    storage.ControlBatch(records=[record]),
                    storage.ArchiveAck(item_status=["stored"]),
                ),
                "QueryControl": (trace, storage.TracePage(records=[record], next_cursor="next")),
                "QueryCoverage": (
                    trace,
                    storage.CoveragePage(items=[storage.Coverage(first_ns=0, last_ns=2**55)]),
                ),
                "ReadExport": (
                    storage.ExportReadRequest(
                        task_id="export", artifact_id="file", wind_farm_id="farm"
                    ),
                    [storage.ExportBlock(data=b"abc"), storage.ExportBlock(offset=3, data=b"def")],
                ),
            },
        ),
    ]

    def handler(expected, response):
        def receive(request, context):
            assert request == expected
            return iter(response) if isinstance(response, list) else response

        return receive

    with ThreadPoolExecutor(max_workers=2) as workers:
        server = grpc.server(workers)
        for module, name, cases in replies:
            peer = getattr(module, name + "Servicer")()
            for method, case in cases.items():
                setattr(peer, method, handler(*case))
            getattr(module, f"add_{name}Servicer_to_server")(peer, server)
        port = server.add_insecure_port("127.0.0.1:0")
        server.start()
        try:
            with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
                for module, name, cases in replies:
                    client = getattr(module, name + "Stub")(channel)
                    for method, (request, expected) in cases.items():
                        result = getattr(client, method)(request, timeout=3)
                        if isinstance(expected, list):
                            result = list(result)
                        assert result == expected, (name, method)
        finally:
            server.stop(0).wait()


def test_runtime_dto_presence_and_wire_tags() -> None:
    response = config.ServiceRuntimeConfigResponse()
    response.energy_evaluator.rules.add().options.parameters.add(name="flag", flag=False)
    response.policies.add(id="signal").signal_spec.reviewed_ms = 0
    restored = config.ServiceRuntimeConfigResponse.FromString(response.SerializeToString())
    assert restored.WhichOneof("config") == "energy_evaluator"
    assert restored.energy_evaluator.rules[0].options.parameters[0].WhichOneof("value") == "flag"
    assert restored.policies[0].signal_spec.HasField("reviewed_ms")
    assert config.ServiceRuntimeConfigResponse.ENERGY_EVALUATOR_FIELD_NUMBER == 17
    assert config.ServiceRuntimeConfigResponse.POLICIES_FIELD_NUMBER == 18
    assert len(config.DomainPolicy.DESCRIPTOR.oneofs_by_name["spec"].fields) == 10
    assert ee_config.Parameter.FromString(b"\x28\x00").WhichOneof("value") == "flag"
    assert cmd.SubmitCommandRequest.OPERATION_ID_FIELD_NUMBER == 7
    assert cmd.CommandItem.OPERATION_ID_FIELD_NUMBER == 6
    assert cmd.GetCommandResultResponse.FEEDBACK_VALUE_FIELD_NUMBER == 13
    assert em.SetControlTargetRequest.DEVICE_ID_FIELD_NUMBER == 8
    assert em.SetControlTargetRequest.RELEASE_FIELD_NUMBER == 9
    restored.energy_manager.trial_plans.add(plan_id="plan", repeats=2)
    assert not restored.HasField("energy_evaluator")
    assert restored.energy_manager.TRIAL_PLANS_FIELD_NUMBER == 9
    assert restored.policies[0].WhichOneof("spec") == "signal_spec"


@pytest.mark.asyncio
async def test_unavailable_methods_cannot_succeed_as_empty_download_or_empty_reply() -> None:
    from storage_service.infrastructure.adapters.inbound.grpc_server import StorageServicer

    server = grpc.aio.server()
    storage_rpc.add_StorageServiceServicer_to_server(object.__new__(StorageServicer), server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            client = storage_rpc.StorageServiceStub(channel)
            with pytest.raises(grpc.aio.AioRpcError) as rejected:
                await client.ReadExport(storage.ExportReadRequest(), timeout=3).read()
            assert rejected.value.code() == grpc.StatusCode.UNIMPLEMENTED
            with pytest.raises(grpc.aio.AioRpcError) as rejected:
                await client.AppendControl(storage.ControlBatch(), timeout=3)
            assert rejected.value.code() == grpc.StatusCode.UNIMPLEMENTED
    finally:
        await server.stop(0)
