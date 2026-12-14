"""隔离供给和取证工具的回归检查。"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from configuration_service.energy_runtime import assemble_energy_manager
from tests.e2e import test_three_exit as exits
from tests.e2e.provision_energy_manager import _UNITS, provision

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_em_supply_is_atomic_and_validates_units(tmp_path: Path) -> None:
    seed = Path(__file__).resolve().parents[3] / "deploy" / "windhub_configuration.sqlite3"
    original = seed.read_bytes()
    output = tmp_path / "copy.db"
    points = {
        role: {"unit": unit, "redis_key": "isolated:" + role} for role, unit in _UNITS.items()
    }
    points["farm_p_meas"] = {"unit": "kW", "redis_key": "isolated:farm"}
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
