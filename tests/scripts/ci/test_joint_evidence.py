"""隔离供给和取证工具的回归检查。"""

from __future__ import annotations

import inspect
import json
import sqlite3
import subprocess
import time
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import grpc
import pytest

from configuration_service.infrastructure.persistence.energy_runtime import assemble_energy_manager
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as pb
from contracts import data_generator_pb2_grpc as generator_rpc
from core.application.runtime_config_model import ConfigSource
from energy_manager.infrastructure.config.runtime_config import prepare_runtime
from storage_service.domain.quality_bitmap import PointQuality
from tests.e2e import test_three_exit as exits
from tests.e2e.provision_energy_manager import provision
from tests.e2e.test_energy_manager_loop import _target_lifetime

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_em_supply_is_atomic_and_validates_units(tmp_path: Path) -> None:
    seed = Path(__file__).resolve().parents[3] / "deploy" / "windhub_configuration.sqlite3"
    original = seed.read_bytes()
    output = tmp_path / "copy.db"
    example = Path(__file__).resolve().parents[2] / "e2e" / "energy_manager_plan.example.json"
    plan = json.loads(example.read_text(encoding="utf-8"))
    points = plan["points"]
    points["p_set"]["unit"] = "W"
    points["p_set"]["revision"] = "r1"
    with pytest.raises(ValueError, match="unit mismatch"):
        provision(seed, output, plan)
    assert not output.exists()
    points["p_set"]["unit"] = "kW"
    provision(seed, output, plan)
    with closing(sqlite3.connect(output)) as db:
        db.row_factory = sqlite3.Row
        runtime = assemble_energy_manager(db, "energy-manager-main")
        assert runtime.enabled and len(runtime.point_bindings) == 14
        assert {
            (point.device_id, point.point_role, point.unit)
            for point in runtime.point_bindings
            if point.point_role in {"q_enabled", "q_external"}
        } == {("WTG_SIM01", "q_enabled", "none"), ("WTG_SIM01", "q_external", "none")}
        assert len(runtime.device_bindings) == 1
    with pytest.raises(FileExistsError):
        provision(seed, output, plan)

    def revision(path: Path) -> tuple[str, str]:
        reader = ConfigurationReader(path)
        active = reader.get_runtime_config(pb.SERVICE_ENERGY_MANAGER, "energy-manager-main")
        commander = reader.get_runtime_config(pb.SERVICE_COMMANDER, "commander-main")
        assert active.config_hash == commander.config_hash

        prepared = prepare_runtime(ConfigSource(active.config_hash, active))
        assert prepared.device_units()[("WTG_SIM01", "p_meas")] == "kW"
        assert prepared.farm_units()["p_meas"] == "kW"

        assert _target_lifetime(active.energy_manager) == timedelta(seconds=5)
        (point,) = [p for p in active.energy_manager.point_bindings if p.commander_point_id]
        return point.expected_commander_revision, commander.config_hash

    assert revision(output)[0] == "r1"
    bound = tmp_path / "bound.db"
    points["p_set"]["revision"] = "@config_hash"
    farm_key = points["farm_p_meas"]["redis_key"]
    points["farm_p_meas"]["redis_key"] = points["p_meas"]["redis_key"]
    with pytest.raises(ValueError, match="duplicate Sink"):
        provision(seed, bound, plan)
    points["farm_p_meas"]["redis_key"] = farm_key
    provision(seed, bound, plan)
    expected, first = revision(bound)
    assert first and expected == first
    with closing(sqlite3.connect(bound)) as db, db:
        db.execute("UPDATE serv_energy_manager SET control_period_s=0.3")
    expected, second = revision(bound)
    assert second != first and expected == second
    assert seed.read_bytes() == original


def test_partial_record_is_deferred_but_corruption_is_fatal(tmp_path: Path) -> None:
    now = datetime.now(UTC)
    config = {"recording_dir": str(tmp_path), "device_id": "d", "point_id": "p"}
    record = json.dumps(
        {
            "generation_id": "gen1",
            "produced_at": now.isoformat(),
            "points": [{"device_id": "d", "point_id": "p", "value": 11}],
        }
    ).encode()
    path = tmp_path / "gen1.jsonl"
    path.write_bytes(record + b"\n" + record[:10])
    assert len(exits._truth(config, "gen1", now)) == 1
    with path.open("ab") as sink:
        sink.write(record[10:] + b"\n")
    assert len(exits._truth(config, "gen1", now)) == 2
    with path.open("ab") as sink:
        sink.write(b"broken\n")
    with pytest.raises(json.JSONDecodeError):
        exits._truth(config, "gen1", now)


def test_redis_window_preserves_identity_and_phase(monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime.now(UTC)
    sample = {"sample_id": "a", "time": now, "value": 1}
    monkeypatch.setattr(time, "sleep", lambda _: None)
    monkeypatch.setattr(exits, "_redis", lambda _, *, since, transition=None: [sample.copy()])
    window = exits._RedisWindow(now)
    assert window.observe({}) == [sample]
    assert exits._RedisWindow(now + timedelta(seconds=1)).observe({}) == []
    sample["value"] = 2
    with pytest.raises(AssertionError, match="identity"):
        window.observe({})


def test_receipt_lookup_only_retries_absent_request(monkeypatch: pytest.MonkeyPatch) -> None:
    from concurrent.futures import ThreadPoolExecutor

    import grpc

    from contracts import commander_pb2 as cmd
    from tests.e2e.test_dcems_control import _query_settled

    ids: list[str] = []
    env = "WIND_HUB_D12_RECEIPT_TEST"
    monkeypatch.setenv(env, "t" * 32)

    class Peer:
        def GetRequestResult(  # noqa: N802
            self, request: cmd.GetRequestResultRequest, context: grpc.ServicerContext
        ) -> cmd.GetRequestResultResponse:
            ids.append(request.request_id)
            if request.request_id == "denied":
                context.abort(grpc.StatusCode.PERMISSION_DENIED, "scope")
            if len(ids) == 1:
                context.abort(grpc.StatusCode.NOT_FOUND, "not visible yet")
            return cmd.GetRequestResultResponse(
                request_id=request.request_id, state="SUCCEEDED", io_settled=True
            )

    with ThreadPoolExecutor(max_workers=1) as pool:
        server = grpc.server(pool)
        handler = grpc.unary_unary_rpc_method_handler(
            Peer().GetRequestResult,
            request_deserializer=cmd.GetRequestResultRequest.FromString,
            response_serializer=cmd.GetRequestResultResponse.SerializeToString,
        )
        service = cmd.DESCRIPTOR.services_by_name["CommanderService"].full_name
        server.add_generic_rpc_handlers(
            (grpc.method_handlers_generic_handler(service, {"GetRequestResult": handler}),)
        )
        port = server.add_insecure_port("127.0.0.1:0")
        endpoint = f"127.0.0.1:{port}"
        server.start()
        try:
            assert _query_settled(endpoint, "same", env).io_settled
            with pytest.raises(grpc.RpcError) as denied:
                _query_settled(endpoint, "denied", env)
            assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
            assert ids == ["same", "same", "denied"]
        finally:
            server.stop(0).wait(timeout=5)


def test_generation_receipt_and_setup_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    import grpc

    from contracts import data_generator_pb2 as dg
    from tests.e2e import test_dcems_control as dc

    env = "WIND_HUB_D12_GENERATION_TEST"
    monkeypatch.setenv(env, "z" * 32)
    monkeypatch.setattr(time, "sleep", lambda _: None)
    api = Mock()
    missing = grpc.RpcError()
    monkeypatch.setattr(missing, "code", lambda: grpc.StatusCode.NOT_FOUND, raising=False)
    applied = dg.GetInputExecutionResponse(request_id="id", state="APPLIED", effective_step=7)
    api.GetInputExecution.side_effect = [missing, applied]
    assert dc._await_applied(api, "g", "id", env) == applied
    assert [
        (c.args[0].generation_id, c.args[0].request_id)
        for c in api.GetInputExecution.call_args_list
    ] == [("g", "id")] * 2
    api.GetInputExecution.side_effect = [applied]
    with pytest.raises(AssertionError):
        dc._await_applied(api, "g", "wrong", env)
    denied = grpc.RpcError()
    monkeypatch.setattr(denied, "code", lambda: grpc.StatusCode.PERMISSION_DENIED, raising=False)
    api.GetInputExecution.side_effect = [denied]
    with pytest.raises(grpc.RpcError):
        dc._await_applied(api, "g", "id", env)
    monkeypatch.setattr(generator_rpc, "DataGeneratorServiceStub", lambda _: api)
    api.StartGeneration.return_value = dg.StartGenerationResponse(
        accepted=True, generation_id="own"
    )
    api.UpdateVariables.side_effect = denied
    api.StopGeneration.return_value = dg.StopGenerationResponse(accepted=True)
    config = {
        "generator": {
            "endpoint": "localhost:1",
            "scenario_id": "s",
            "device_id": "d",
            "token_env": env,
        }
    }
    with pytest.raises(grpc.RpcError):
        next(inspect.unwrap(dc.running_generation)(config))
    api.StopGeneration.assert_called_once()
    assert api.StopGeneration.call_args.args[0].generation_id == "own"


def test_feedback_requires_distinct_latest_samples(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.e2e import test_control_matrix as matrix

    now = datetime.now(UTC)
    measurement = {
        "sql": "SELECT 1",
        "dcems_device_id": "a",
        "dcems_point_id": "p",
        "source_device_id": "s",
        "source_point_id": "q",
        "lower": 0,
        "upper": 2,
        "min_samples": 3,
    }
    phase = {"measurements": [measurement], "feedback_timeout_s": 1}
    rows = [{"time": now + timedelta(seconds=i), "value": 1} for i in range(3)]
    for samples in (
        [rows[0]] * 3,
        [*rows, {"time": now + timedelta(seconds=4), "value": 9}],
        rows[::-1],
    ):
        ticks = iter([0, 0, 2])
        monkeypatch.setattr(matrix, "_dcems", lambda _, *, since, data=samples: data)
        monkeypatch.setattr(time, "monotonic", lambda t=ticks: next(t))
        monkeypatch.setattr(time, "sleep", lambda _: None)
        if samples[0] == rows[2]:
            result = matrix._feedback({"id": "test"}, phase, now, {})
            assert isinstance(rows[2]["time"], datetime)
            assert result["measurements"][0]["last_time"] == rows[2]["time"].isoformat()
        else:
            with pytest.raises(AssertionError, match="actual DCEMS"):
                matrix._feedback({"id": "test"}, phase, now, {})


def test_concurrent_receipts_survive_separate_event_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    from tests.e2e import test_control_safety as safety

    pages = Mock(side_effect=[{"second": "02"}, {"second": "02"}, {"first": "01"}])
    monkeypatch.setattr(safety, "_events", lambda *_: [])
    monkeypatch.setattr(safety, "_ingress_times", pages)
    monkeypatch.setattr(time, "sleep", lambda _: None)
    assert list(
        safety._concurrent_requests({"gateway_id": "g"}, set(), datetime.now(UTC), "p")
    ) == [
        "first",
        "second",
    ]
    assert pages.call_count == 3


def test_gateway_event_pages_and_route(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    from contracts import commander_pb2 as command
    from contracts import common_pb2 as common
    from tests.e2e import test_dcems_control as dc

    now = datetime.now(UTC)

    def write(task: str, point: str, request: str) -> common.Event:
        event = common.Event(
            event_id=f"event-{request}",
            source=task,
            message=f"variable={json.dumps(point)} protocol write event {request}",
        )
        event.timestamp.FromDatetime(now)
        return event

    unrelated = write("g2", "P", "other")
    old = write("g1", "P", "old")
    old.timestamp.FromDatetime(now - timedelta(seconds=1))
    seen = write("g1", "P", "seen")
    hit = write("g1", "P", "target")
    pages = [
        common.GetEventsResponse(
            events=[unrelated, old, seen, write("g1", "Q", "q")], next_page_token="4"
        ),
        common.GetEventsResponse(events=[hit]),
    ]
    calls = []

    def query(request, **kwargs):
        calls.append((request.page_token, request.to_time.ToJsonString()))
        return pages.pop(0)

    stub = Mock()
    stub.GetEvents.side_effect = query
    monkeypatch.setattr(common_rpc, "CommonServiceStub", lambda _: stub)
    env = "WIND_HUB_D12_EVENT_TOKEN"
    monkeypatch.setenv(env, "z" * 32)
    gateway = {"gateway_id": "g1", "endpoint": "localhost:1", "token_env": env}
    assert dc._request_id({seen.event_id}, gateway, issued_at=now, point="P") == "target"
    assert calls == [("", calls[0][1]), ("4", calls[0][1])]
    pages.extend([common.GetEventsResponse(events=[hit, seen])])
    with pytest.raises(AssertionError, match="ambiguous"):
        dc._request_id(set(), gateway, issued_at=now, point="P")
    hit.message = "protocol write event legacy"
    with pytest.raises(AssertionError, match="unscoped"):
        dc._new_requests([hit], "g1", "P", set(), now)
    result = command.GetRequestResultResponse()
    result.commands.add(device_id="turbine", point_id="p_set")
    dc._verify_route(result, ("turbine", "p_set"))
    with pytest.raises(AssertionError, match="target differs"):
        dc._verify_route(result, ("turbine", "q_set"))


@pytest.mark.parametrize(
    "scenario", ["unrelated", "target", "lost", "timeout", "rejected", "unsent"]
)
def test_outage_observation_needs_continuous_scoped_history(
    scenario: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from unittest.mock import Mock

    from contracts import common_pb2 as common
    from tests.e2e import test_control_safety as safety

    config = {
        "control_safety": {
            "CTRL-08": {
                "point": "P",
                "value": 50,
                "outage_hold_seconds": 1,
                "vendor_register": 41557,
                "stale_expiration_seconds": 1,
            }
        },
        "generator": {},
        "gateway_g1": {"container": "g", "gateway_id": "task"},
        "dcems": {},
        "business_project": "test",
    }
    anchor = common.Event(event_id="anchor")
    writes = [
        common.Event(
            event_id=str(i), source="another", message=f'variable="P" protocol write event req{i}'
        )
        for i in range(162)
    ]
    writes.append(
        common.Event(event_id="q", source="task", message='variable="Q" protocol write event q')
    )
    if scenario == "target":
        writes.append(
            common.Event(event_id="p", source="task", message='variable="P" protocol write event p')
        )
    for event in writes:
        event.timestamp.FromDatetime(datetime.now(UTC) + timedelta(seconds=1))
    after = writes if scenario == "lost" else [*writes, anchor]
    recover = Mock()

    monkeypatch.setenv("WIND_HUB_G1_TRACE_DIR", str(tmp_path))
    monkeypatch.setattr(safety, "_wait_single_ready", Mock())
    config["dcems"] = {"plant_ip": "a"}
    trace = tmp_path / "test-gateway_g1.trace"
    trace.touch()

    def issue(*args: Any) -> dict[str, str]:
        if scenario != "unsent":
            trace.write_text(
                f"{time.time_ns()} 1 a b 99 15021 1 24 00010000000b0110a25500020442480000\n"
            )
        if scenario in {"timeout", "unsent"}:
            raise TimeoutError
        return {"code": "503" if scenario == "rejected" else "200"}

    send = Mock(side_effect=issue)
    monkeypatch.setattr(safety, "_events", Mock(side_effect=[[anchor], after]))
    monkeypatch.setattr(safety, "_route", lambda *_: ("wtg", "p_set"))
    monkeypatch.setattr(safety, "_write", send)
    monkeypatch.setattr(safety, "_recover", recover)
    monkeypatch.setattr(safety, "_docker", Mock())
    monkeypatch.setattr(safety, "_login", Mock())
    monkeypatch.setattr(safety, "docker_inspect", lambda *_: {"State": {"Paused": True}})
    monkeypatch.setattr(time, "sleep", lambda _: None)
    monkeypatch.setattr(safety, "_outage_results", Mock(return_value=[]))
    monkeypatch.setattr(
        safety,
        "_truth",
        lambda cfg, gen, since, **kwargs: [
            {"sequence": i, "time": since + timedelta(seconds=i), "value": 100000}
            for i in (-1, 0, 1)
        ],
    )
    check = safety.test_ctrl08_paused_gateway_cannot_apply_stale_oem_write
    if scenario in {"unrelated", "timeout", "rejected"}:
        check(config, "generation", tmp_path)
    else:
        reason = {
            "target": "post-outage write",
            "lost": "incomplete G1 history",
            "unsent": "no matching vendor write",
        }
        with pytest.raises(AssertionError, match=reason[scenario]):
            check(config, "generation", tmp_path)
    proof = json.loads((tmp_path / "ctrl08-ingress.json").read_text())
    assert proof["target_request_ids"] == (["p"] if scenario == "target" else [])
    send.assert_called_once()
    recover.assert_called_once_with("g", "test")


@pytest.mark.parametrize("confirmed", [True, False])
def test_paused_generator_timeout_still_checks_receipt(
    confirmed: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from unittest.mock import Mock

    from contracts import commander_pb2 as cmd
    from tests.e2e import test_control_safety as safety

    config = {
        "control_safety": {"CTRL-09": {"point": "P", "value": 50}},
        "gateway_g1": {"gateway_id": "task"},
        "generator": {"container": "generator"},
        "dcems": {},
        "business_project": "test",
    }
    result = cmd.GetRequestResultResponse(request_id="r", state="UNKNOWN")
    result.commands.add(
        device_id="wtg", point_id="p_set", outcome="CONFIRMED_SUCCESS" if confirmed else "UNKNOWN"
    )
    recover = Mock()
    send = Mock(side_effect=TimeoutError)
    settle = Mock(return_value=result)
    config["commander"] = {"endpoint": "isolated"}
    monkeypatch.setattr(safety, "_events", Mock(return_value=[]))
    monkeypatch.setattr(safety, "_route", lambda *_: ("wtg", "p_set"))
    monkeypatch.setattr(safety, "_write", send)
    monkeypatch.setattr(safety, "_request_id", Mock(return_value="r"))
    monkeypatch.setattr(safety, "_settled", settle)
    monkeypatch.setattr(safety, "_recover", recover)
    monkeypatch.setattr(safety, "_docker", Mock())
    monkeypatch.setattr(safety, "_login", Mock())
    monkeypatch.setattr(safety, "docker_inspect", lambda *_: {"State": {"Paused": True}})
    monkeypatch.setattr(safety, "_wait_single_ready", Mock())
    reason = "unexecuted physical command" if confirmed else "timed out"
    with pytest.raises(AssertionError, match=reason):
        safety.test_ctrl09_command_receipt_cannot_claim_unexecuted_physical_input(
            tmp_path, config, "generation"
        )
    send.assert_called_once()
    settle.assert_called_once_with(config["commander"], "r", ingress=config["gateway_g1"])
    recover.assert_called_once_with("generator", "test")


def test_grid_phases_require_same_step_and_current_generation(tmp_path: Path) -> None:
    from tests.e2e.test_control_matrix import _grid_proof

    example = Path(__file__).resolve().parents[2] / "e2e/manifest.example.json"
    cases = json.loads(example.read_text())["control_cases"]
    source = {"recording_dir": str(tmp_path)}
    # 文件系统 mtime 可能略落后于 wall clock；留出余量避免新鲜度检查误跳过。
    now = datetime.now(UTC) - timedelta(seconds=1)
    for case_id in ("CTRL-05", "CTRL-06"):
        previous = 50.0
        case = cases[case_id]
        for phase in case["phases"]:
            phase["feedback_timeout_s"] = 0.2
            hz = phase["input_updates"][0]["value"]
            rate = (hz - previous) / 0.05

            def record(stamp: datetime, rocof: float, hz: float = hz) -> str:
                return (
                    json.dumps(
                        {
                            "generation_id": "current",
                            "sequence": 1 if stamp == now else 2,
                            "execution_only": stamp == now,
                            "produced_at": stamp.isoformat(),
                            "points": [
                                {
                                    "device_id": "GRID_SIM01",
                                    "point_id": "grid_frequency_2",
                                    "value": hz,
                                },
                                {
                                    "device_id": "GRID_SIM01",
                                    "point_id": "frequency_rocof",
                                    "value": rocof,
                                },
                            ],
                        }
                    )
                    + "\n"
                )

            (tmp_path / "record.jsonl").write_text(
                record(now, rate) + record(now + timedelta(milliseconds=100), 0)
            )
            proof = _grid_proof(source, "current", now, case, phase)
            assert proof["hz"] == hz
            assert proof["rocof_hz_s"] == (0 if phase["phase_kind"] == "recovery" else rate)
            previous = hz


def test_recovery_rejects_pre_recovery_sample(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.e2e import test_full_chain_fault as fault

    now = datetime.now(UTC)
    sample = {"device_id": "wtg", "point_id": "p", "time": now, "value": 1.0, "quality": "GOOD"}
    stale = {**sample, "time": now - timedelta(milliseconds=1)}
    config = {"generator": {}, "tolerance": {"seconds": 1, "value_relative": 0.01}}
    monkeypatch.setattr(fault, "_truth", lambda *_: [stale, sample])
    rows = {key: [sample] for key in ("dcems", "redis", "storage_rpc", "tdengine")}
    rows["dcems"] = [stale]
    monkeypatch.setattr(fault, "_outlets", lambda *_: rows)
    diagnostic = tmp_path / "recovery.json"
    with pytest.raises(pytest.fail.Exception, match="No common fresh"):
        fault._wait_common(config, "current", now, 0.1, diagnostic)
    assert json.loads(diagnostic.read_text())["outlets"]["dcems"]["fresh"] == 0
    rows["dcems"].append(sample)
    matched, _ = fault._wait_common(config, "current", now, 1, diagnostic)
    assert matched == sample


def test_control_feedback_units_and_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.e2e import test_dcems_control as control

    start = datetime.now(UTC)

    def query(config: dict[str, Any], *, since: datetime) -> list[dict[str, Any]]:
        assert since == start
        assert config["measurement_point_id"] == "emsPowAct"
        return [{"value": 450.0}]

    monkeypatch.setattr(control, "_dcems", query)
    config = {
        "feedback_sql": "SELECT 1",
        "feedback_point": "emsPowAct",
        "measurement_point_id": "other",
    }
    assert (
        control._power_feedback({**config, "feedback_sql_unit": "kW"}, since=start)[0]["value"]
        == 450000
    )
    assert (
        control._power_feedback({**config, "feedback_sql_unit": "W"}, since=start)[0]["value"]
        == 450
    )
    with pytest.raises(ValueError, match="feedback_sql_unit"):
        control._power_feedback({**config, "feedback_sql_unit": "kvar"}, since=start)


def test_rejected_ingress_reports_only_matching_request(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    from contracts import common_pb2 as common
    from tests.e2e import test_dcems_control as control

    events = [
        common.Event(
            source=source,
            error_code="REJECTED",
            message=f"forward REJECTED: {identity} reason=StatusCode.{reason} private-detail",
        )
        for source, identity, reason in [
            ("g1", "id", "INVALID_ARGUMENT"),
            ("g1", "id2", "NOT_FOUND"),
            ("other", "id", "PERMISSION_DENIED"),
        ]
    ]
    monkeypatch.setattr(control, "_events", Mock(return_value=events))
    monkeypatch.setattr(control, "_query_settled", Mock(side_effect=AssertionError("missing")))
    with pytest.raises(AssertionError, match="INVALID_ARGUMENT") as failure:
        control._settled(
            {"endpoint": "isolated", "gateway_query_token_env": "ref"},
            "id",
            ingress={"gateway_id": "g1"},
        )
    assert all(
        token not in str(failure.value)
        for token in ("NOT_FOUND", "PERMISSION_DENIED", "private-detail")
    )


def test_storage_drain_requires_assignment_and_settlement() -> None:
    from contracts import storage_service_pb2 as storage
    from tests.e2e.test_full_chain_fault import _drained, _progress

    stats = storage.GetStorageStatsResponse()
    assert not _drained(stats)
    partition = stats.partitions.add(partition=2, lag=1)
    assert not _drained(stats)
    partition.lag = 0
    partition.block_reason = "schema"
    assert not _drained(stats)
    assert _progress(stats)["partitions"][0]["block"] == "schema"
    partition.block_reason = ""
    stats.buffer_rows = 1
    assert not _drained(stats)
    stats.buffer_rows = 0
    stats.replay_in_progress = True
    assert not _drained(stats)
    stats.replay_in_progress = False
    assert _drained(stats)


def test_control_draft_rejects_incomplete_phases_and_wrong_spelling() -> None:
    from tests.e2e.test_control_matrix import _validate_phases

    example = Path(__file__).resolve().parents[2] / "e2e/manifest.example.json"
    cases = json.loads(example.read_text())["control_cases"]
    for case_id in ("CTRL-05", "CTRL-06"):
        case = cases[case_id]
        _validate_phases(case)
        with pytest.raises(AssertionError, match="missing phases"):
            _validate_phases({**case, "phases": case["phases"][:3]})
    cases["CTRL-01"]["phases"][2]["control_point"] = "ctrlReactPow"
    with pytest.raises(AssertionError, match="ctrlReActPow"):
        _validate_phases(cases["CTRL-01"])


def test_outage_queries_command_and_real_execution_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import MagicMock, Mock

    import grpc

    from contracts import commander_pb2 as cmd
    from contracts import commander_pb2_grpc as cmd_rpc
    from contracts import data_generator_pb2 as dg
    from contracts import data_generator_pb2_grpc as dg_rpc
    from tests.e2e import test_control_safety as safety

    config = {
        "commander": {"endpoint": "test", "gateway_query_token_env": "query"},
        "gateway_g2": {},
        "generator": {"endpoint": "test", "token_env": "dg"},
    }
    response = cmd.GetRequestResultResponse(request_id="req", state="FAILED", io_settled=True)
    response.commands.add(command_id="id", error_code="EXECUTION_FAILED", message="not-for-report")
    response.commands[0].dispatched_at.FromSeconds(1)
    monkeypatch.setattr(safety, "_device_event", Mock(return_value="device-write"))
    commander = Mock()
    commander.GetRequestResult.return_value = response
    generator = Mock()
    generator.GetInputExecution.return_value = dg.GetInputExecutionResponse(
        request_id="device-write", state="APPLIED", effective_step=22
    )
    monkeypatch.setattr(grpc, "insecure_channel", MagicMock())
    monkeypatch.setattr(cmd_rpc, "CommanderServiceStub", Mock(return_value=commander))
    monkeypatch.setattr(dg_rpc, "DataGeneratorServiceStub", Mock(return_value=generator))
    monkeypatch.setattr(safety, "_metadata", Mock(return_value=()))
    (record,) = safety._outage_results(config, "gen", ["req"])
    assert "not-for-report" not in json.dumps(record)
    assert record["commands"][0]["error_code"] == "EXECUTION_FAILED"
    assert record["commands"][0]["effective_step"] == 22
    assert commander.GetRequestResult.call_args.args[0].request_id == "req"
    assert generator.GetInputExecution.call_args.args[0] == dg.GetInputExecutionRequest(
        generation_id="gen", request_id="device-write"
    )
    commander.SubmitCommand.assert_not_called()
    generator.UpdateVariables.assert_not_called()


def test_fixed_prefix_still_requires_all_confirmations() -> None:
    from contracts import storage_service_pb2 as storage
    from tests.e2e.test_full_chain_fault import _drained, _prefix_drained, _watermarks

    stats = storage.GetStorageStatsResponse(buffer_rows=7)
    p = stats.partitions.add(
        topic="t", partition=1, committed_next_offset=11, last_confirmed_offset=10, lag=2
    )
    stats.partitions.add(topic="t", partition=0, last_confirmed_offset=-1)
    marks = _watermarks(stats)
    assert not _prefix_drained(stats, marks)
    p.committed_next_offset = 13
    assert not _prefix_drained(stats, marks)
    p.last_confirmed_offset = 12
    assert _prefix_drained(stats, marks) and not _drained(stats)
    stats.replay_in_progress = True
    assert not _prefix_drained(stats, marks)
    stats.replay_in_progress = False
    p.blocked_offset = 13
    assert not _prefix_drained(stats, marks)
    p.ClearField("blocked_offset")
    stats.partitions.add(topic="t", partition=1)
    assert not _prefix_drained(stats, marks)
    del stats.partitions[1:]
    assert not _prefix_drained(stats, marks)
    assert not _prefix_drained(stats, {})


def test_feedback_accumulates_overlapping_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    from tests.e2e import test_control_matrix as matrix

    now = datetime.now(UTC)
    rows = [{"time": now + timedelta(milliseconds=i), "value": i} for i in range(5)]
    measurement = {
        "sql": "SELECT 1",
        "dcems_device_id": "a",
        "dcems_point_id": "p",
        "source_device_id": "s",
        "source_point_id": "q",
        "lower": 0,
        "upper": 4,
        "min_samples": 5,
    }
    monkeypatch.setattr(matrix, "_dcems", Mock(side_effect=[rows[:3], rows[2:]]))
    monkeypatch.setattr(time, "sleep", lambda _: None)
    result = matrix._feedback(
        {"id": "test"}, {"measurements": [measurement], "feedback_timeout_s": 2}, now, {}
    )
    assert result["measurements"][0]["count"] == 5


def test_direction_uses_only_approved_phase_limit() -> None:
    from tests.e2e.test_control_matrix import _response_limit

    assert _response_limit({"expected_direction": "RECOVER", "maximum_recovery_error": 0}) == 0
    assert _response_limit({"expected_direction": "LIMITED", "maximum_delta": 1}) == 1
    for missing in (0, True, float("inf"), "REPLACE_APPROVED_MIN_DELTA", None):
        with pytest.raises(AssertionError, match="BLOCKED"):
            _response_limit({"expected_direction": "UP", "minimum_delta": missing})


def test_first_prefix_drain_cannot_be_overwritten(monkeypatch: pytest.MonkeyPatch) -> None:
    from contracts import storage_service_pb2 as storage
    from tests.e2e import test_full_chain_fault as fault

    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    stats = storage.GetStorageStatsResponse()
    p = stats.partitions.add(topic="t", partition=1, lag=4, last_confirmed_offset=-1)
    window = fault._DrainWindow({("t", 1): 3}, stats, 0)
    late = fault._DrainWindow({("t", 1): 3}, stats, 0)
    unstable = fault._DrainWindow({("t", 1): 5}, stats, 0)
    initial = window.first
    assert initial is None
    clock[0] = 120
    p.committed_next_offset = 4
    p.last_confirmed_offset = 3
    window.observe(stats)
    unstable.observe(stats)
    assert unstable.first is None
    clock[0] = 121
    late.observe(stats)
    assert late.first is None
    p.block_reason = "fault"
    window.observe(stats)
    assert window.first is not None
    assert window.first["elapsed_s"] == 120
    assert window.first["progress"]["partitions"][0]["block"] == ""
    assert not fault._prefix_drained(stats, window.marks)


def test_fifo_correlates_admission_execution_and_physical_order() -> None:
    from tests.e2e.test_control_safety import _fifo_order

    records = []
    events = []
    for index, command in enumerate(("z", "a")):
        identity = {
            "command_id": command,
            "request_id": command + "-req",
            "device_id": "wtg",
            "point_id": "p",
        }
        records.append({**identity, "settled": True, "effective_step": index + 1})
        for state, stamp in zip(
            ("ACCEPTED", "EXECUTING", "SUCCEEDED"),
            (index, 2 + index * 2, 3 + index * 2),
            strict=True,
        ):
            events.append(
                {
                    **identity,
                    "state": state,
                    "caller_id": "gateway",
                    "outcome": "CONFIRMED_SUCCESS",
                    "occurred_at": f"2026-12-16T00:00:0{stamp}Z",
                }
            )
    assert _fifo_order(records[::-1], events[::-1]) == ["z", "a"]
    for invalid in [
        events[:-1],
        events + [events[0]],
        [*events[:4], {**events[4], "occurred_at": events[1]["occurred_at"]}, events[5]],
    ]:
        with pytest.raises(AssertionError):
            _fifo_order(records, invalid)
    assert _fifo_order(
        [
            {**records[0], "execution": "OVERWRITTEN"},
            {**records[1], "effective_step": 1, "execution": "APPLIED"},
        ],
        events,
    ) == ["z", "a"]
    with pytest.raises(AssertionError, match="physical"):
        _fifo_order([records[0], {**records[1], "effective_step": 1}], events)


def test_wire_proof_excludes_wrong_target_value_and_late_write() -> None:
    from tests.e2e.test_control_safety import _paused_writes

    start = datetime.now(UTC)
    end = start + timedelta(seconds=1)
    row = {"function": 16, "register": 41557, "time": start.timestamp(), "words": "43e10000"}
    case = {"vendor_register": 41557, "value": 450}
    assert _paused_writes([row], case, start, end) == 1
    for key, value in (
        ("function", 3),
        ("register", 41558),
        ("time", end.timestamp()),
        ("words", "00000000"),
    ):
        assert _paused_writes([{**row, key: value}], case, start, end) == 0


def test_control_response_is_bound_to_identity_not_column_order() -> None:
    from tests.e2e.test_control_matrix import _require_farm_entry, _response_channels

    p = {"source_point_id": "P", "dcems_device_id": "one"}
    q = {**p, "source_point_id": "Q"}
    phase = {"dcems_device_id": "one", "measurements": [p, q], "response_point_id": "Q"}
    assert _response_channels("CTRL-01", phase) == [q, p]
    with pytest.raises(AssertionError, match="ambiguous"):
        _response_channels("CTRL-01", {**phase, "measurements": [q, q]})
    with pytest.raises(AssertionError, match="farm"):
        _require_farm_entry(phase)
    _require_farm_entry({**phase, "dcems_device_id": "plant"})


def test_outage_rejects_transient_execution_and_recording_gap() -> None:
    from tests.e2e.test_control_safety import _unchanged_target

    start = datetime.now(UTC)
    end = start + timedelta(seconds=2)
    steps = [(i, start + timedelta(seconds=i), 100.0) for i in range(-1, 4)]
    _unchanged_target(steps, start, end)
    with pytest.raises(AssertionError, match="discontinuous"):
        _unchanged_target(steps[:2] + steps[3:], start, end)
    with pytest.raises(AssertionError, match="setpoint"):
        _unchanged_target(steps[:2] + [(1, steps[2][1], 450.0)] + steps[3:], start, end)


def test_grid_measurement_cannot_report_qualification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import MagicMock

    from tests.e2e import test_control_matrix as matrix

    monkeypatch.setattr(grpc, "insecure_channel", MagicMock())
    monkeypatch.setattr(matrix, "_inject_env", lambda _: "TOKEN_ENV")
    monkeypatch.setattr(matrix, "_disturbance", lambda *_: ["id"])
    monkeypatch.setattr(
        matrix,
        "_grid_proof",
        lambda *args: {"time": args[2].isoformat(), "hz": 50.2, "rocof_hz_s": 2},
    )
    monkeypatch.setattr(
        matrix, "_feedback", lambda *args, **kwargs: {"measurements": [{"count": 5}]}
    )
    path = tmp_path / "measure.json"
    case = {"id": "CTRL-05", "phases": [{"phase_kind": "high_frequency", "input_updates": [{}]}]}
    config = {"generator": {"endpoint": "mock"}, "dcems": {}}
    matrix._measure_grid(case, config, "gen", path)
    result = json.loads(path.read_text())
    assert result["status"] == "MEASURED" and result["qualified"] is False
    with pytest.raises(AssertionError):
        matrix._measure_grid({**case, "id": "CTRL-03"}, config, "gen", path)


def test_physical_skew_does_not_mask_delivery_loss(tmp_path: Path) -> None:
    from tests.e2e.reconcile import reconcile_fault_evidence

    now = datetime.now(UTC)
    stamp = now.isoformat()

    def save(name: str, data: Any) -> None:
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")

    def check() -> dict[str, Any]:
        return reconcile_fault_evidence(
            tmp_path, max_time_error_seconds=0.02, relative_value_error=0.005
        )

    save("summary.json", {"accepted": 1, "good": 1, "dg": 1, "case": "redis", "source": 1})
    save(
        "ids.json",
        {"source": 1, "kafka": 1, "duplicates": 0, "identity_conflict": 0, "missing": []},
    )
    item = {
        "sample_time": stamp,
        "sample_id": "s",
        "point_id": "p",
        "quality": "good",
        "value": 123.0,
    }
    target: dict[str, Any] = {"batch": [stamp, [item], [0, 12, stamp, [item]]]}
    save("target.json", target)
    row = {"time": stamp, "device_id": "d", "point_id": "p", "quality": "GOOD", "value": 123.0}
    rows = {
        "dg": [{**row, "time": (now - timedelta(milliseconds=40)).isoformat()}],
        "td": [row],
        "rpc": [row],
    }
    save("rows.json", rows)
    result = check()
    assert result["dg_to_collector"]["matched"] == 0 and result["js_to_kafka"] == "PASS"
    assert result["persistent_target"]["td"]["status"] == "PASS"
    save("rows.json", {**rows, "td": []})
    assert check()["persistent_target"]["td"]["status"] == "FAIL"
    target["batch"][2][3] = [{**item, "sample_id": "changed"}]
    save("target.json", target)
    assert check()["js_to_kafka"] == "FAIL"


def test_range_rejection_is_specific_to_the_real_entry() -> None:
    from tests.e2e.test_control_matrix import _range_watch, _verify_range_rejection

    case = json.loads((Path(__file__).parents[2] / "e2e/manifest.example.json").read_text())[
        "control_cases"
    ]["CTRL-01"]
    phase = case["phases"][-1]
    assert _range_watch(case["id"], phase) == 30
    for change in (
        {"control_value": 450},
        {"control_point": "ctrlReActPow"},
        {"rejection_watch_s": 0},
    ):
        with pytest.raises(AssertionError):
            _range_watch(case["id"], {**phase, **change})
    refusal = {"code": "400", "msg": "有功设定值超出范围: 0-2000.0"}
    _verify_range_rejection(refusal)
    for change in ({"code": "200"}, {"msg": "unauthorized"}, {"code": "500"}):
        with pytest.raises(AssertionError):
            _verify_range_rejection({**refusal, **change})


def test_command_steps_need_independent_setpoints() -> None:
    from tests.e2e.test_control_safety import _physical_writes

    now = datetime.now(UTC)
    records = [{"command_id": "a", "effective_step": 5}, {"command_id": "b", "effective_step": 7}]
    audit = [
        {"command_id": name, "state": "ACCEPTED", "requested_value": v}
        for name, v in (("a", "100000"), ("b", "250000"))
    ]
    commands = [{"value": 250}, {"value": 100}]
    rows = [
        {"sequence": 5, "time": now, "value": 100000},
        {"sequence": 7, "time": now + timedelta(milliseconds=200), "value": 250000},
    ]
    assert [r["watts"] for r in _physical_writes(records[::-1], audit, commands, rows)] == [
        100000,
        250000,
    ]
    for invalid in (rows[1:], rows + rows, [{**rows[0], "value": 250000}, rows[1]]):
        with pytest.raises(AssertionError):
            _physical_writes(records, audit, commands, invalid)


def test_delayed_feedback_rejects_stale_and_late_results(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from tests.e2e import test_control_safety as safety

    now = datetime.now(UTC)
    clock = [0.0]

    def advance(seconds: float) -> None:
        clock[0] += seconds

    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", advance)
    case = {"feedback": {}, "expected_lower": 200, "expected_upper": 300}
    sample = {"time": now + timedelta(seconds=2), "value": 250}
    pages = iter(
        [
            [],
            [dict(sample, time=now)],
            [dict(sample, time=now + timedelta(seconds=1), value=600)],
            [sample],
        ]
    )
    monkeypatch.setattr(safety, "_actual_feedback", lambda *_: next(pages))
    path = tmp_path / "feedback.json"
    assert safety._wait_feedback({}, case, now, 4, path)[-1] == sample

    def late(*args: object) -> list[dict[str, Any]]:
        advance(10)
        return [sample]

    monkeypatch.setattr(safety, "_actual_feedback", late)
    with pytest.raises(AssertionError, match="no in-range"):
        safety._wait_feedback({}, case, now, 4, path)


def test_float32_diagnosis_excludes_ambiguous_values() -> None:
    from tests.e2e.reconcile import _float32_timing

    row = {"quality": "GOOD", "time": datetime.now(UTC), "value": 450000.001}
    assert isinstance(row["time"], datetime)
    other = {**row, "time": row["time"] + timedelta(milliseconds=38), "value": 450000.0}
    result = _float32_timing([row], [other], 0.02)
    assert result["outside_tolerance"] == 1 and result["median_delta_ms"] == 38
    assert _float32_timing([row, row], [other], 0.02)["unique_pairs"] == 0
    assert _float32_timing([row], [other, other], 0.02)["unique_pairs"] == 0


def test_steady_wind_isolated_tracking(tmp_path: Path) -> None:
    from data_generator.domain.services.turbine import Turbine
    from data_generator.domain.services.weather import WeatherModel
    from tests.support.prepare_control_e2e_supply import create

    root = Path(__file__).resolve().parents[3]
    db_path = tmp_path / "control.db"
    create(
        root / "deploy/windhub_configuration.sqlite3",
        db_path,
        root / "third_party/dc-ems/app/server/data.json",
        tmp_path / "data.json",
        reactive_unit="kvar",
        steady_wind=True,
    )
    with closing(sqlite3.connect(db_path)) as db:
        scenario, models = db.execute(
            "SELECT scenario, model_parameters FROM task_data_generator "
            "WHERE id='data-generator:control-10'"
        ).fetchone()
        (plant,) = db.execute(
            "SELECT scenario FROM task_data_generator WHERE id='data-generator:plant-10'"
        ).fetchone()
    assert json.loads(plant)["weather"]["site-a"]["wind"]["turbulence_intensity"] > 0
    site = json.loads(scenario)["weather"]["site-a"]
    assert site["wind"]["turbulence_intensity"] == 0
    weather = WeatherModel("site-a", site)
    turbine = Turbine(json.loads(models)["models"]["wtg_sim_physical"]["parameters"])
    for step in range(1, 901):
        target = 2000000 if step < 5 else 450000
        out = turbine.advance(
            0.1,
            weather.advance(0.1, step * 0.1),
            {"control_mode": 1, "active_power_setpoint": target},
            690,
        )
        if step >= 300:
            assert 405000 <= out["active_power"] <= 495000


def test_storage_numeric_evidence_rejects_boolean() -> None:
    value = SimpleNamespace(WhichOneof=lambda _: "value_i64", value_i64=True)
    with pytest.raises(AssertionError):
        exits._storage_good_value(value, PointQuality.GOOD)
    value.value_i64 = 1
    assert exits._storage_good_value(value, PointQuality.GOOD) == 1


def test_recovery_requires_applied_hash_and_dependency_readiness(monkeypatch, tmp_path):
    from contracts import common_pb2 as common
    from tests.e2e import test_recovery as recovery

    states = iter([("stale", "READY"), ("active", "RECOVERING"), ("active", "READY")])

    def status(_):
        digest, health = next(states)
        return common.GetServiceStatusResponse(
            runtime_state=common.RUNTIME_READY,
            config_hash=digest,
            dependencies=[common.DependencyHealth(health=health)],
        )

    monkeypatch.setattr(recovery, "_service_status", status)
    monkeypatch.setattr(time, "sleep", lambda _: None)
    trace = tmp_path / "trace"
    recovery._healthy({}, seconds=2, expected="active", trace=trace)
    assert [json.loads(r)["applied_hash"] for r in trace.read_text().splitlines()] == [
        "stale",
        "active",
        "active",
    ]


@pytest.mark.parametrize("last", [250, 450])
@pytest.mark.parametrize("overwrite", [False, True])
def test_ctrl07_final_setpoint_feedback(
    last: int, overwrite: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from tests.e2e import test_control_safety as safety

    case: dict[str, Any] = {
        "commands": [{"value": 250}, {"value": 450}],
        "expected_lower": 247500,
        "expected_upper": 252500,
        "feedback": {},
    }
    now = datetime.now(UTC)
    records = []
    audit = []
    rows = []
    for i, target in enumerate((700 - last, last)):
        identity = {
            "request_id": f"r{i}",
            "command_id": f"c{i}",
            "device_id": "wtg",
            "point_id": "p",
        }
        step = 1 if overwrite else i + 1
        hidden = overwrite and not i
        records.append(
            {
                **identity,
                "settled": True,
                "effective_step": step,
                "execution": "OVERWRITTEN" if hidden else "APPLIED",
            }
        )
        for j, state in enumerate(("ACCEPTED", "EXECUTING", "SUCCEEDED")):
            audit.append(
                {
                    **identity,
                    "state": state,
                    "caller_id": "gateway",
                    "outcome": "CONFIRMED_SUCCESS",
                    "requested_value": target * 1000,
                    "occurred_at": (now + timedelta(milliseconds=i * 3 + j)).isoformat(),
                }
            )
        if not hidden:
            rows.append(
                {"sequence": step, "value": target * 1000, "time": now + timedelta(seconds=step)}
            )
    fifo = safety._fifo_order(records[::-1], audit[::-1])
    final = safety._physical_writes(records[::-1], audit, case["commands"], rows)[-1]
    assert final["command_id"] == fifo[-1]
    low, high = safety._final_feedback_bounds(case, final["watts"])
    assert (low, high) == (last * 1000 - 2500, last * 1000 + 2500)
    active = {**case, "expected_lower": low, "expected_upper": high}
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", lambda dt: clock.__setitem__(0, clock[0] + dt))
    for value in ((700 - last) * 1000, high + 1, low - 1, low, high):
        sample = {"time": final["time"] + timedelta(seconds=1), "value": value}
        monkeypatch.setattr(safety, "_actual_feedback", lambda *_, s=sample: [s])
        args: tuple[dict[str, Any], dict[str, Any], datetime, float, Path] = (
            {},
            active,
            final["time"],
            clock[0] + 1,
            tmp_path / "feedback.json",
        )
        if low <= value <= high:
            assert safety._wait_feedback(*args) == [sample]
        else:
            with pytest.raises(AssertionError, match="no in-range"):
                safety._wait_feedback(*args)
    for a, b in [(0, 500000), (247500, 253000), (300000, 299000), (float("nan"), 252500)]:
        with pytest.raises(AssertionError):
            safety._final_feedback_bounds(
                {**case, "expected_lower": a, "expected_upper": b}, last * 1000
            )


def test_readers_exclude_only_pre_window_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    old = (start - timedelta(seconds=5.15)).isoformat()
    stamp = start.isoformat()
    config = {
        "db_container": "db",
        "compose_project": "test",
        "db_password_env": "WIND_HUB_D12_PASSWORD",
        "user_env": "WIND_HUB_D12_USER",
        "database": "lab",
        "sql": "SELECT 1",
        "device_id": "d",
        "measurement_point_id": "p",
        "source_device_id": "wind",
        "source_point_id": "power",
    }
    monkeypatch.setenv(config["db_password_env"], "isolated")
    monkeypatch.setenv(config["user_env"], "test")
    monkeypatch.setattr(exits, "docker_inspect", lambda *_: None)
    result = SimpleNamespace(stdout=f"d\tp\t{old}\t\tBAD\nd\tp\t{stamp}\t12\tGOOD\n")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: result)
    assert [r["value"] for r in exits._dcems(config, since=start)] == [12]
    with pytest.raises(ValueError):
        exits._dcems(config, since=start - timedelta(seconds=6))
    result.stdout = f"d\tp\t{stamp}\t12\tBAD\n"
    with pytest.raises(AssertionError):
        exits._dcems(config, since=start)
    row = {"sample_time": old, "value": 1, "quality": "BAD", "device_id": "d", "point_id": "p"}
    monkeypatch.setattr(exits, "_redis_payload", lambda _: row)
    assert exits._redis({}, since=start) == []
    row["sample_time"] = stamp
    with pytest.raises(AssertionError):
        exits._redis({}, since=start)


def test_soak_delayed_history_cannot_replace_the_source(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.e2e import test_soak as soak

    now = datetime.now(UTC)
    source = exits._sample(17, now, "GOOD", device_id="d", point_id="p")
    wrong = {**source, "device_id": "other"}
    cfg = {
        "tolerance": {"seconds": 1, "value_relative": 0.005},
        "storage": {},
        "tdengine": {"sql": "SELECT ts FROM lab WHERE device_id=1 ORDER BY ts DESC LIMIT 2048"},
    }
    td = [source]
    storage = [wrong]
    monkeypatch.setattr(soak, "_tdengine", lambda *a, **kw: td)
    monkeypatch.setattr(soak, "_storage", lambda *a: storage)
    record: dict[str, Any] = {"history": {}}
    pending = [(source, record)]
    soak._history_progress(cfg, pending, now)
    assert pending and set(record["history"]) == {"tdengine"}
    td.clear()
    storage[:] = [{**source, "time": now + timedelta(seconds=5)}]
    soak._history_progress(cfg, pending, now)
    assert pending
    storage[:] = [source]
    soak._history_progress(cfg, pending, now)
    assert not pending and set(record["history"]) == {"tdengine", "storage_rpc"}


@pytest.mark.parametrize("channel", ["power", "matrix", "safety"])
def test_control_query_uses_fixed_lower_bound(
    channel: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.e2e import test_control_matrix as matrix
    from tests.e2e import test_control_safety as safety
    from tests.e2e import test_dcems_control as control

    start = datetime(2026, 1, 1, tzinfo=UTC)
    config = {
        "db_container": "db",
        "compose_project": "lab",
        "db_password_env": "WIND_HUB_D12_PASSWORD",
        "user_env": "WIND_HUB_D12_USER",
        "database": "db",
        "device_id": "d",
        "measurement_point_id": "p",
        "feedback_sql": "SELECT 1",
        "source_device_id": "a",
        "source_point_id": "q",
    }
    measurement = {
        "dcems_device_id": "d",
        "dcems_point_id": "p",
        "source_device_id": "a",
        "source_point_id": "q",
        "sql": "SELECT 1",
        "lower": 1,
        "upper": 15,
        "min_samples": 3,
    }
    monkeypatch.setenv(config["db_password_env"], "isolated")
    monkeypatch.setenv(config["user_env"], "user")
    monkeypatch.setattr(exits, "docker_inspect", lambda *_: None)
    valid = "".join(
        f"d\tp\t{(start+timedelta(seconds=i)).isoformat()}\t12\tGOOD\n" for i in range(3)
    )
    result = SimpleNamespace(stdout="")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: result)

    def read() -> None:
        if channel == "power":
            assert control._power_feedback(config, since=start)[0]["time"] == start
        elif channel == "safety":
            assert safety._actual_feedback(config, measurement, start)[0]["time"] == start
        else:
            phase = {"measurements": [measurement], "feedback_timeout_s": 1}
            assert (
                matrix._feedback({"id": "test"}, phase, start, config)["measurements"][0]["count"]
                == 3
            )

    result.stdout = f"d\tp\t{(start-timedelta(microseconds=1)).isoformat()}\t\tBAD\n" + valid
    read()
    result.stdout = f"d\tp\t{start.isoformat()}\t\tGOOD\n" + valid
    with pytest.raises(ValueError):
        read()
    result.stdout = f"d\tp\t{start.isoformat()}\t12\tBAD\n" + valid
    with pytest.raises(AssertionError):
        read()


@pytest.mark.parametrize("baseline", [True, False])
@pytest.mark.parametrize("offset", [-5.15, 0, 0.1])
def test_fault_quality_boundaries(
    baseline: bool, offset: float, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """预热阶段早于本代的坏点不参评，恢复后至首样的坏点仍须报告。"""
    from tests.e2e import test_full_chain_fault as fault

    start = datetime.now(UTC)
    first = start + timedelta(seconds=6)
    bad = first + timedelta(seconds=offset)
    config = {
        "device_id": "d",
        "measurement_point_id": "p",
        "source_device_id": "a",
        "source_point_id": "x",
        "db_container": "db",
        "compose_project": "lab",
        "db_password_env": "WIND_HUB_D12_PASSWORD",
        "user_env": "WIND_HUB_D12_USER",
        "database": "lab",
        "sql": "SELECT 1",
    }
    manifest = {
        "generator": {},
        "dcems": config,
        "redis": {},
        "tdengine": {},
        "storage": {},
        "tolerance": {"seconds": 1, "value_relative": 0.01},
    }
    sample = {"device_id": "a", "point_id": "x", "time": first, "value": 1.0, "quality": "GOOD"}
    monkeypatch.setenv(config["db_password_env"], "fixture")
    monkeypatch.setenv(config["user_env"], "user")
    monkeypatch.setattr(exits, "docker_inspect", lambda *_: None)
    rows = f"d\tp\t{first.isoformat()}\t1\tGOOD\nd\tp\t{bad.isoformat()}\t0\tBAD\n"
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: SimpleNamespace(stdout=rows))
    monkeypatch.setattr(fault, "_truth", lambda *_: [sample])
    monkeypatch.setattr(exits._RedisWindow, "observe", lambda *_: [sample])
    monkeypatch.setattr(fault, "_tdengine", lambda *a, **kw: [sample])
    monkeypatch.setattr(fault, "_storage", lambda *_: [sample])
    path = tmp_path / "quality.json"
    if baseline and offset < 0:
        proof, _ = fault._wait_common(manifest, "current", start, 2, path, baseline=True)
        assert proof == sample
    elif baseline:
        # 过渡期坏值不得终止首次轮询，也不得凭更早或同刻的有效值通过。
        monkeypatch.setattr(fault, "_storage_stats", lambda _: None)
        monkeypatch.setattr(fault, "_progress", lambda _: {})
        with pytest.raises(pytest.fail.Exception, match="No common fresh"):
            fault._wait_common(manifest, "current", start, 0.1, path, baseline=True)
        assert "BAD" in path.with_suffix(".quality.jsonl").read_text()
        assert json.loads(path.read_bytes())["since"] == first.isoformat()
    else:
        with pytest.raises(AssertionError, match="BAD"):
            fault._wait_common(manifest, "current", start, 2, path, baseline=baseline)
        details = json.loads(path.read_bytes())
        assert details["outlet"] == "dcems"
        assert details["since"] == (first if baseline else start).isoformat()


def test_fault_window_does_not_slide(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.e2e import test_full_chain_fault as fault

    start = datetime.now(UTC)
    first = start + timedelta(seconds=1)
    sample = {"device_id": "d", "point_id": "p", "quality": "GOOD", "time": first, "value": 1.0}
    later = {**sample, "time": first + timedelta(seconds=1)}
    recordings = iter([[later, sample], [later]])
    monkeypatch.setattr(fault, "_truth", lambda *_: next(recordings))
    monkeypatch.setattr(time, "sleep", lambda _: None)
    starts = []

    def outlets(config, since, end, window):
        starts.append((since, window.since))
        return {
            k: [later] if len(starts) == 2 else []
            for k in ("dcems", "redis", "tdengine", "storage_rpc")
        }

    monkeypatch.setattr(fault, "_outlets", outlets)
    manifest = {"generator": {}, "tolerance": {"seconds": 1, "value_relative": 0.01}}
    proof, _ = fault._wait_common(manifest, "g", start, 2, tmp_path / "fault.json", baseline=True)
    assert proof == later and starts == [(first, first)] * 2
