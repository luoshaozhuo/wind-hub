"""以 gRPC 历史服务测试替身验证分页取证、回执丢失和选择隔离。"""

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
from energy_evaluator.infrastructure.ingestion import position, prepare
from energy_evaluator.infrastructure.replay import Replays
from energy_evaluator.infrastructure.service import Prepared, Service
from tests.energy_evaluator.test_ingest import POINTS, record, setup_config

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
            for i in range(4, 8) if request.page_token else range(4):
                item = group.rows.add(quality=b"\x15")
                item.sample_time.FromMilliseconds(selector.start_time.ToMilliseconds() + i * 100)
                for value in (10 if i < 2 else 20, 10 if i < 4 else 20, 10):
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
        dto.sources[0].bootstrap_servers.append("localhost:9092")
        dto.bases[0].options.source_ref = "basis"
        device = DeviceSource(
            "collector",
            frozenset({"task"}),
            "dev_" + "b" * 64,
            "pt_" + "a" * 64,
            "wind_turbine",
            POINTS,
        )
        feeds = prepare(dto, {"k": {"wtg_001": device}}, "test")
        feed = feeds[("c", "topic")]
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
                for i in range(9):
                    service.ingestion.consume(feed, 0, i, b"farm:wtg_001", record(i))
                old = ledger.db.execute("SELECT result_id FROM ee_selection").fetchone()[0]
                detail = ledger.detail("farm", old)
                before = position(ledger, feed.source, 0)
                access = Access(
                    Grant("actor", "farm", frozenset({("DEVICE", "wtg_001")})),
                    frozenset({"StartReplay", "GetReplay"}),
                    frozenset({"basis"}),
                )
                req = pb.ReplayRequest(
                    request_id="r",
                    rule_id="r",
                    basis_version="v1",
                    replay_mode="ORIGINAL",
                    evidence_refs=["basis"],
                )
                req.scope.CopyFrom(
                    pb.Scope(
                        farm_id="farm",
                        target_ids=["wtg_001"],
                        target_scope="DEVICE",
                        window=detail.summary.window,
                    )
                )
                replay = Replays(service, History(f"127.0.0.1:{port}", token))
                try:
                    for mode, error in (
                        ("outage", RuntimeError),
                        ("empty", ValueError),
                        ("cycle", ValueError),
                    ):
                        failure = mode
                        with pytest.raises(error):
                            await asyncio.wait_for(asyncio.to_thread(replay.start, req, access), 5)
                        assert ledger.detail("farm", old) == detail
                        assert position(ledger, feed.source, 0) == before
                    failure = ""

                    def check() -> None:
                        if pages:
                            raise PermissionError

                    pages.clear()
                    with pytest.raises(PermissionError):
                        await asyncio.to_thread(replay.start, req, access, recheck=check)
                    assert pages == ["", "next"]
                    assert not ledger.db.execute(
                        "SELECT 1 FROM ee_batch WHERE mode='REPLAY'"
                    ).fetchone()
                    assert not ledger.db.execute("SELECT 1 FROM ee_request").fetchone()
                    pages.clear()

                    async def lose_response() -> None:
                        await asyncio.to_thread(replay.start, req, access)
                        raise TimeoutError("reply lost after acceptance")

                    with pytest.raises(TimeoutError, match="reply lost"):
                        await lose_response()
                    assert ledger.db.execute("SELECT count(*) FROM ee_request").fetchone()[0] == 1
                    accepted = await asyncio.to_thread(replay.start, req, access)
                    assert ledger.db.execute("SELECT count(*) FROM ee_request").fetchone()[0] == 1
                    assert replay.start(req, access) == accepted
                    assert pages == ["", "next"]
                    req.replay_mode = "SPECIFIED"
                    with pytest.raises(ConflictError):
                        replay.start(req, access)
                    req.replay_mode = "ORIGINAL"
                    req.request_id = "r2"
                    async with asyncio.timeout(5):
                        while replay.get(accepted.key, access).state in {"QUEUED", "RUNNING"}:
                            await asyncio.sleep(0.01)
                    another = await asyncio.to_thread(replay.start, req, access)
                    assert another.key != accepted.key
                    assert pages == ["", "next", "", "next"]
                finally:
                    await asyncio.to_thread(replay.close)
                status = replay.get(pb.ReplayKey(farm_id="farm", start_request_id="r"), access)
                assert status.state == "COMPLETED" and status.key == accepted.key
                new = ledger.db.execute(
                    "SELECT id FROM ee_event WHERE batch_id=?", (status.key.batch_id,)
                ).fetchone()[0]
                assert (
                    new != old
                    and ledger.detail("farm", new).summary.event_id == detail.summary.event_id
                )
                assert ledger.db.execute("SELECT result_id FROM ee_selection").fetchone()[0] == old
                assert position(ledger, feed.source, 0) == before
                assert replay.get(another.key, access).state == "COMPLETED"
                other = ledger.db.execute(
                    "SELECT id FROM ee_event WHERE batch_id=?", (another.key.batch_id,)
                ).fetchone()[0]
                first, second = ledger.detail("farm", new), ledger.detail("farm", other)
                assert first.summary.metrics and first.summary.metrics == second.summary.metrics
                assert first.evidence_refs == second.evidence_refs
                assert first.summary.event_id == second.summary.event_id
                assert first.summary.original_verdict == second.summary.original_verdict == "PASS"
                assert ledger.detail("farm", old) == detail
            finally:
                for consumer in service.consumers.values():
                    await consumer.client.stop()
    finally:
        await provider.stop(0)
