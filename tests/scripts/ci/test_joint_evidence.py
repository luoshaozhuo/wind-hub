"""隔离供给和取证工具的回归检查。"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from configuration_service.energy_runtime import assemble_energy_manager
from configuration_service.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource
from energy_manager.infrastructure.config.runtime_config import prepare_runtime
from tests.e2e import test_three_exit as exits
from tests.e2e.provision_energy_manager import _UNITS, provision
from tests.e2e.test_energy_manager_loop import _target_lifetime

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_em_supply_is_atomic_and_validates_units(tmp_path: Path) -> None:
    seed = Path(__file__).resolve().parents[3] / "deploy" / "windhub_configuration.sqlite3"
    original = seed.read_bytes()
    output = tmp_path / "copy.db"
    # 这里只检查 DTO 组装，状态占位点不能作为实际控制许可。
    identities = {
        "p_meas": "sim_active_power",
        "q_meas": "sim_reactive_power",
        "p_avail_rep": "sim_available_power",
    }
    points = {
        role: {
            "unit": unit,
            "redis_key": "isolated:" + role,
            "business_point_id": identities.get(role, "sim_running_status"),
        }
        for role, unit in _UNITS.items()
    }
    points["farm_p_meas"] = {
        "unit": "kW",
        "redis_key": "isolated:farm",
        "business_point_id": "sim_plant_active_power",
    }
    points["p_set"] = {"unit": "W", "revision": "r1", "point_id": "test-set"}
    plan = {"device_id": "WTG_SIM01", "rated_kw": 2000, "q_limit_kvar": 500, "points": points}
    with pytest.raises(ValueError, match="unit mismatch"):
        provision(seed, output, plan)
    assert not output.exists()
    points["p_set"]["unit"] = "kW"
    provision(seed, output, plan)
    with closing(sqlite3.connect(output)) as db:
        db.row_factory = sqlite3.Row
        runtime = assemble_energy_manager(db, "energy-manager-main")
        assert runtime.enabled and len(runtime.point_bindings) == 12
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
    points["farm_p_meas"]["redis_key"] = points["p_meas"]["redis_key"]
    with pytest.raises(ValueError, match="duplicate Sink"):
        provision(seed, bound, plan)
    points["farm_p_meas"]["redis_key"] = "isolated:farm"
    provision(seed, bound, plan)
    expected, first = revision(bound)
    assert first and expected == first
    with closing(sqlite3.connect(bound)) as db, db:
        db.execute("UPDATE serv_energy_manager SET t_state_s=0.3")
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
    monkeypatch.setattr(exits.time, "sleep", lambda _: None)
    monkeypatch.setattr(exits, "_redis", lambda _: [sample.copy()])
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
    from contracts import commander_pb2_grpc as rpc
    from tests.e2e.test_dcems_control import _query_settled

    ids: list[str] = []
    env = "WIND_HUB_D12_RECEIPT_TEST"
    monkeypatch.setenv(env, "t" * 32)

    class Peer(rpc.CommanderServiceServicer):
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
        rpc.add_CommanderServiceServicer_to_server(Peer(), server)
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
    monkeypatch.setattr(dc.time, "sleep", lambda _: None)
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
    monkeypatch.setattr(dc.generator_rpc, "DataGeneratorServiceStub", lambda _: api)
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
        next(dc.running_generation.__wrapped__(config))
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
        monkeypatch.setattr(matrix, "_dcems", lambda _, data=samples: data)
        monkeypatch.setattr(matrix.time, "monotonic", lambda t=ticks: next(t))
        monkeypatch.setattr(matrix.time, "sleep", lambda _: None)
        if samples[0] == rows[2]:
            result = matrix._feedback({"id": "test"}, phase, now, {})
            assert result["measurements"][0]["last_time"] == rows[2]["time"].isoformat()
        else:
            with pytest.raises(AssertionError, match="actual DCEMS"):
                matrix._feedback({"id": "test"}, phase, now, {})


def test_concurrent_receipts_survive_separate_event_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    from tests.e2e import test_control_safety as safety

    pages = Mock(side_effect=[["first"], ["first"], ["second"]])
    monkeypatch.setattr(safety, "_new_requests", pages)
    monkeypatch.setattr(safety.time, "sleep", lambda _: None)
    assert safety._concurrent_requests({}, set(), datetime.now(UTC)) == ["first", "second"]
    assert pages.call_count == 3
