"""XMOD-004: third-party Modbus G1 command to Commander and simulated PLC."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.cross_module.real_plc_contract import verify_plc_protocol
from tests.e2e.test_dcems_control import (
    _api,
    _await_applied,
    _command_evidence,
    _device_event,
    _events,
    _inject_env,
    _input_metadata,
    _login,
    _metadata,
    _request_id,
    _require_active_control_hash,
    _require_commander_gateway_query,
    _require_control_token_pair,
    _require_modbus_g1_control_mapping,
    _settled,
    _verified_feedback,
    _verify_route,
    _wait_single_ready,
)

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.docker,
    pytest.mark.real_service,
    pytest.mark.slow,
]


@pytest.mark.parametrize("protocol", ["modbus", "iec104", "ads"])
@pytest.mark.int_tc("XMOD-TC-004-01")
def test_xmod_tc_004_vendor_gateway_commander_real_plc(
    int_manifest: dict[str, Any], int_segment: dict[str, Any], int_evidence_dir: Path, protocol: str
) -> None:
    """Vendor server must write G1 Modbus; DG must physically execute via G2."""
    assert int_segment["protocol"] == protocol
    verify_plc_protocol(int_manifest, int_segment)
    generator = int_segment["generator"]
    dcems = int_segment["dcems"]
    ingress = int_segment["gateway_g1"]
    commander = int_segment["commander"]
    _require_control_token_pair(
        int_manifest["roles"]["gateway_g1"],
        int_manifest["roles"]["commander"],
        int_manifest["project"],
        commander["gateway_query_token_env"],
    )
    _require_active_control_hash(int_manifest["config_hash"], ingress, commander)
    commander_port = _require_commander_gateway_query(
        commander, generator["device_id"], int_manifest["config_hash"]
    )
    route = _require_modbus_g1_control_mapping(
        ingress,
        generator["device_id"],
        dcems["control_point"],
        commander_port=commander_port,
        expected_hash=int_manifest["config_hash"],
    )
    session = _login(dcems)

    with grpc.insecure_channel(generator["endpoint"]) as channel:
        api = dg_rpc.DataGeneratorServiceStub(channel)
        started = api.StartGeneration(
            dg.StartGenerationRequest(scenario_id=generator["scenario_id"]),
            metadata=_metadata(generator["token_env"]),
            timeout=20,
        )
        assert started.accepted and started.generation_id, started
        try:
            mode_id = str(uuid4())
            configured = api.UpdateVariables(
                dg.UpdateVariablesRequest(
                    generation_id=started.generation_id,
                    device_id=generator["device_id"],
                    request_id=mode_id,
                    values=[
                        dg.VariableUpdate(
                            point_id="control_mode",
                            value=common.ScalarValue(sint64_value=1),
                        )
                    ],
                ),
                metadata=_input_metadata(_inject_env(generator), 20),
                timeout=20,
            )
            assert configured.accepted
            _await_applied(api, started.generation_id, mode_id, _inject_env(generator))

            _wait_single_ready(
                int_segment, started.generation_id, int_evidence_dir / f"{protocol}-ready.jsonl"
            )
            # 厂商就绪期间可能发生隔离或换代。仅复查，不解锁、不重发。
            assert (
                _require_commander_gateway_query(
                    commander, generator["device_id"], int_manifest["config_hash"]
                )
                == commander_port
            )
            before = {event.event_id for event in _events(ingress, "protocol write event")}
            issued_at = datetime.now(UTC)
            target = float(dcems["command_value_kw"])
            reply = _api(
                os.environ[dcems["url_env"]],
                "/api/config/setParam",
                token=session,
                body={"param": {f"{dcems['device_id']}_{dcems['control_point']}": target}},
            )
            assert reply.get("code") == "200", reply
            request_id = _request_id(
                before, ingress, issued_at=issued_at, point=dcems["control_point"]
            )
            settled = _settled(commander, request_id, ingress=ingress)
            _verify_route(settled, route)
            assert settled.state == "SUCCEEDED" and settled.io_settled, _command_evidence(settled)
            assert len(settled.commands) == 1
            result = settled.commands[0]
            assert (
                result.state == "SUCCEEDED"
                and result.outcome == "CONFIRMED_SUCCESS"
                and result.io_settled
                and result.command_id
            ), result
            execution = _await_applied(
                api,
                started.generation_id,
                _device_event(
                    {**int_manifest["roles"]["gateway_g2"], **int_segment["gateway_g2"]}, result
                ),
                _inject_env(generator),
            )
            assert execution.state == "APPLIED" and execution.effective_step > 0
            feedback = _verified_feedback(
                dcems,
                generator,
                started.generation_id,
                route,
                execution.effective_step,
                issued_at,
                target,
                float(int_segment.get("feedback_timeout_s", 90)),
            )
            evidence = {
                "tc": "XMOD-TC-004-01",
                "run_id": int_manifest["run_id"],
                "protocol": int_segment["protocol"],
                "source": "actual DCEMS application and unique G1 Modbus write",
                "gateway_ingress": ingress["gateway_id"],
                "request_id": request_id,
                "command_id": result.command_id,
                "device_event_id": execution.request_id,
                "physical_generation_id": started.generation_id,
                "effective_step": execution.effective_step,
                "feedback_count": len(feedback),
                "protocol_ack_as_execution_proof": False,
            }
            (int_evidence_dir / f"xmod-004-{protocol}.json").write_text(
                json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        finally:
            stopped = api.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=_metadata(generator["token_env"]),
                timeout=20,
            )
            assert stopped.accepted, stopped
