"""Real DCEMS-issued Modbus control through Gateway1, Commander, its target Gateway Task and DG.

No test client writes the industrial control register. The sole control source
is the actual third-party DCEMS web/server application. Per the frozen design
the vendor control write enters on Gateway1 (plant control network); the
request identity anchor is therefore the Gateway1 ingress event, never the
Gateway2 execution-side event.
"""

from __future__ import annotations

import base64
import hmac
import json
import math
import os
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

import grpc
import pytest

from contracts import commander_pb2 as commander
from contracts import commander_pb2_grpc as commander_rpc
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config_pb
from contracts import data_generator_pb2 as generator
from contracts import data_generator_pb2_grpc as generator_rpc
from contracts.scalar_codec import decode_scalar
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.test_three_exit import _dcems, _sql

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _metadata(token_env: str) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {require_token(token_env)}"),)


def _inject_env(generator_config: dict) -> str:
    """Authorized model-input credential (variables_update), never the lifecycle one."""
    return str(generator_config.get("inject_token_env") or generator_config["token_env"])


def _api(url: str, path: str, *, token: str | None = None, body: object = None) -> dict:
    assert url.startswith(
        (
            "http://127.0.0.1:",
            "http://localhost:",
            "https://127.0.0.1:",
            "https://localhost:",
        )
    ), "DCEMS control API must be accessible only through isolated loopback"
    headers = {"Accept": "application/json"}
    if token:
        headers["token"] = token
    payload = None
    if body is not None:
        payload = json.dumps(body, allow_nan=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    # The caller must supply a trusted CA chain; never turn off certificate
    # verification simply to make an isolated test pass.
    request = Request(
        url + path,
        data=payload,
        method="POST" if body is not None else "GET",
        headers=headers,
    )
    with urlopen(request, timeout=15) as response:
        assert response.status == 200
        result = json.loads(response.read(65536))
    assert isinstance(result, dict)
    return result


def _login(config: dict) -> str:
    user = os.environ[config["username_env"]]
    password = os.environ[config["password_env"]]
    now = str(int(time.time() * 1000))
    header = base64.b64encode(f"{now}/{user}/{password}".encode()).decode("ascii")
    reply = _api(os.environ[config["url_env"]], "/api/login?" + urlencode({"auth": header}))
    assert reply.get("code") == "200", "real DCEMS login rejected isolated test user"
    token = reply["data"]
    assert isinstance(token, dict) and token
    return str(next(iter(token)))


def _events(config: dict, filter_text: str) -> list[common.Event]:
    with grpc.insecure_channel(config["endpoint"]) as channel:
        rpc = common_rpc.CommonServiceStub(channel)
        result = rpc.GetEvents(
            common.GetEventsRequest(page_size=200, filter=filter_text),
            metadata=_metadata(config["token_env"]),
            timeout=10,
        )
    return list(result.events)


def _require_active_control_hash(expected_hash: str, ingress: dict, commander_config: dict) -> None:
    """Reject stale Gateway/Commander instances before a real DCEMS control attempt."""
    assert len(expected_hash) == 64
    for name, config in (("gateway_g1", ingress), ("commander", commander_config)):
        with grpc.insecure_channel(config["endpoint"]) as channel:
            rpc = common_rpc.CommonServiceStub(channel)
            current = rpc.GetConfig(
                common.Empty(),
                metadata=_metadata(config["token_env"]),
                timeout=10,
            )
        assert current.config_hash == expected_hash, (
            f"BLOCKED: {name} active config_hash differs from signed control manifest; "
            "restart the isolated service after configuration supply and re-sign"
        )


def _require_control_token_pair(
    gateway_container: dict, commander_container: dict, project: str, query_token_env: str
) -> None:
    """比对隔离容器中的实际成对令牌，不记录任何令牌原文。"""
    gateway = docker_inspect(
        gateway_container["container"], gateway_container.get("project", project)
    )
    commander_state = docker_inspect(
        commander_container["container"], commander_container.get("project", project)
    )

    def credential(state: dict, name: str) -> str:
        entries = [
            item.split("=", 1)[1] for item in state["Config"]["Env"] if item.startswith(name + "=")
        ]
        assert len(entries) == 1 and len(entries[0]) >= 32, (
            f"BLOCKED: isolated container credential {name} is not provisioned"
        )
        return entries[0]

    source = credential(gateway, "WIND_HUB_GATEWAY_COMMANDER_TOKEN")
    target = credential(commander_state, "WIND_HUB_COMMANDER_GATEWAY_TOKEN")
    test_caller = require_token(query_token_env)
    assert hmac.compare_digest(source, target) and hmac.compare_digest(source, test_caller), (
        "BLOCKED: G1 outbound / Commander inbound / test gateway-query tokens differ"
    )


def _require_commander_gateway_query(config: dict, device_id: str, expected_hash: str) -> int:
    """同一 Gateway 调用者查询提交结果，绝不使用 CLI 身份绕过请求隔离。"""
    credential = config.get("gateway_query_token_env")
    assert isinstance(credential, str) and credential.startswith(
        ("WIND_HUB_INT_", "WIND_HUB_D12_")
    ), "BLOCKED: gateway_query_token_env must name a dedicated isolated credential"
    assert credential != config["token_env"], "BLOCKED: CLI and Gateway callers must differ"
    with grpc.insecure_channel(config["endpoint"]) as channel:
        common_client = common_rpc.CommonServiceStub(channel)
        active = common_client.GetConfig(common.Empty(), metadata=_metadata(credential), timeout=10)
        current = config_pb.CommanderRuntimeConfig()
        assert active.applied_config.Unpack(current), "BLOCKED: missing Commander DTO"
        assert active.config_hash == expected_hash, "BLOCKED: stale Commander configuration"
        device = (
            commander_rpc.CommanderServiceStub(channel)
            .GetDevice(common.ObjectId(id=device_id), metadata=_metadata(credential), timeout=10)
            .device
        )
    assert device.device_id == device_id and device.revision == expected_hash, (
        "BLOCKED: Gateway caller cannot read the current Commander target"
    )
    assert 1 <= current.service.port <= 65535
    return int(current.service.port)


def _require_modbus_g1_control_mapping(
    ingress: dict, target_device_id: str, control_point: str, *, commander_port: int
) -> None:
    """Verify actual G1 DTO serves Modbus and routes its command to the PLC identity."""
    with grpc.insecure_channel(ingress["endpoint"]) as channel:
        response = common_rpc.CommonServiceStub(channel).GetConfig(
            common.Empty(), metadata=_metadata(ingress["token_env"]), timeout=10
        )
    dto = config_pb.GatewayRuntimeConfig()
    assert response.applied_config.Unpack(dto), "BLOCKED: G1 has no active Gateway DTO"
    tasks = [task for task in dto.tasks if task.id == ingress["gateway_id"]]
    assert len(tasks) == 1 and tasks[0].effective_enabled, (
        "BLOCKED: active G1 control task is missing"
    )
    task = tasks[0]
    devices = [device for device in dto.devices if device.device_id == task.device_id]
    assert len(devices) == 1 and devices[0].protocol == "modbus", (
        "BLOCKED: DCEMS G1 must serve Modbus independently of PLC protocol"
    )
    table = next(
        (item for item in dto.point_tables if item.table_name == devices[0].point_table_name),
        None,
    )
    assert table is not None and table.protocol == "modbus"
    controls = {field.column: decode_scalar(field.value) for field in task.control_parameters}
    settings = json.loads(controls["control"])
    remote = settings["target"]["endpoint"]
    assert isinstance(remote, str) and remote.rpartition(":")[2] == str(commander_port), (
        "BLOCKED: G1 Commander target port differs from the active Commander listener"
    )
    assert settings["target"]["token_env"] == "WIND_HUB_GATEWAY_COMMANDER_TOKEN", (
        "BLOCKED: G1 control must use its dedicated Commander Gateway identity"
    )
    matches = [
        mapping for mapping in settings["mappings"] if mapping["variable_id"] == control_point
    ]
    assert len(matches) == 1, "BLOCKED: G1 command register has no unique mapping"
    target = matches[0]
    assert target.get("target_device_id") or task.device_id == target_device_id, (
        "BLOCKED: cross-protocol Commander route requires an explicit target device"
    )
    assert target.get("target_device_id", task.device_id) == target_device_id, (
        "BLOCKED: G1 control mapping targets the wrong physical PLC"
    )


def _request_id(before: set[str], config: dict, *, issued_at: datetime) -> str:
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        for event in _events(config, "protocol write event"):
            if (
                event.event_id not in before
                and event.HasField("timestamp")
                and event.timestamp.ToDatetime(tzinfo=UTC) >= issued_at
                and "protocol write event " in event.message
            ):
                request_id = event.message.split("protocol write event ", 1)[1].strip()
                assert request_id, "protocol write event lacks Commander request identity"
                return request_id
        time.sleep(0.25)
    raise AssertionError("real DCEMS Modbus command produced no Gateway1 ingress write event")


def _settled(config: dict, request_id: str) -> commander.GetRequestResultResponse:
    return _query_settled(config["endpoint"], request_id, config["gateway_query_token_env"])


def _query_settled(
    endpoint: str, request_id: str, token_env: str
) -> commander.GetRequestResultResponse:
    """按原提交者身份查结算结果，绝不重新提交命令。"""
    with grpc.insecure_channel(endpoint) as channel:
        rpc = commander_rpc.CommanderServiceStub(channel)
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            # Gateway 事件可能先于 Commander 持久化。仅重查原请求，禁止重发控制。
            try:
                result = rpc.GetRequestResult(
                    commander.GetRequestResultRequest(request_id=request_id),
                    metadata=_metadata(token_env),
                    timeout=min(10, max(0.01, deadline - time.monotonic())),
                )
            except grpc.RpcError as exc:
                if exc.code() != grpc.StatusCode.NOT_FOUND or time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
                continue
            if result.state in {
                "SUCCEEDED",
                "FAILED",
                "UNKNOWN",
                "INTERRUPTED",
                "NOT_SENT",
                "PARTIAL",
            }:
                assert result.request_id == request_id, "Commander request identity changed"
                return result
            time.sleep(0.25)
    raise AssertionError("Commander did not settle protocol-originated request")


def _await_applied(
    stub: generator_rpc.DataGeneratorServiceStub,
    generation_id: str,
    command_id: str,
    token_env: str,
) -> generator.GetInputExecutionResponse:
    deadline = time.monotonic() + 25
    last: generator.GetInputExecutionResponse | None = None
    while time.monotonic() < deadline:
        last = stub.GetInputExecution(
            generator.GetInputExecutionRequest(
                generation_id=generation_id,
                request_id=command_id,
            ),
            metadata=_metadata(token_env),
            timeout=10,
        )
        if last.state == "APPLIED":
            assert last.effective_step > 0
            return last
        assert last.state == "PENDING", last
        time.sleep(0.2)
    raise AssertionError(f"DG did not physically apply {command_id}: {last}")


@pytest.fixture
def running_generation(live_e2e: dict) -> Iterator[str]:
    """Start and stop only this test's actual physical generation.

    The operating mode is pre-set through the same authorized model-input
    channel a commissioning engineer would use: the turbine model only
    tracks an OEM power setpoint in constant-demand control mode, so the
    fixture engages mode 1 before any DCEMS command is issued.
    """
    config = live_e2e["generator"]
    with grpc.insecure_channel(config["endpoint"]) as channel:
        api = generator_rpc.DataGeneratorServiceStub(channel)
        started = api.StartGeneration(
            generator.StartGenerationRequest(scenario_id=config["scenario_id"]),
            metadata=_metadata(config["token_env"]),
            timeout=20,
        )
        assert started.accepted and started.generation_id, started
        mode_request = str(uuid4())
        accepted = api.UpdateVariables(
            generator.UpdateVariablesRequest(
                generation_id=started.generation_id,
                device_id=config["device_id"],
                request_id=mode_request,
                values=[
                    generator.VariableUpdate(
                        point_id="control_mode",
                        value=common.ScalarValue(sint64_value=1),
                    )
                ],
            ),
            metadata=_metadata(_inject_env(config)),
            timeout=20,
        )
        assert accepted.accepted and accepted.request_id == mode_request, accepted
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            execution = api.GetInputExecution(
                generator.GetInputExecutionRequest(
                    generation_id=started.generation_id,
                    request_id=mode_request,
                ),
                metadata=_metadata(_inject_env(config)),
                timeout=10,
            )
            if execution.state == "APPLIED":
                assert execution.effective_step > 0
                break
            time.sleep(0.2)
        else:
            raise AssertionError("DG did not apply the turbine operating mode precondition")
        try:
            yield started.generation_id
        finally:
            stopped = api.StopGeneration(
                generator.StopGenerationRequest(generation_id=started.generation_id),
                metadata=_metadata(config["token_env"]),
                timeout=20,
            )
            assert stopped.accepted, stopped


def test_real_dcems_command_produces_generator_execution_and_return_feedback(
    live_e2e: dict, evidence_dir: Path, running_generation: str
) -> None:
    config = live_e2e
    dcems = config["dcems"]
    for key in ("gateway_g1", "gateway_g2", "commander", "generator"):
        docker_inspect(config[key]["container"], config["business_project"])
    docker_inspect(dcems["db_container"], dcems["compose_project"])
    ingress = config["gateway_g1"]
    _require_control_token_pair(
        config["gateway_g1"],
        config["commander"],
        config["business_project"],
        config["commander"]["gateway_query_token_env"],
    )
    _require_active_control_hash(
        config["configuration"]["expected_config_hash"], ingress, config["commander"]
    )
    commander_port = _require_commander_gateway_query(
        config["commander"],
        config["generator"]["device_id"],
        config["configuration"]["expected_config_hash"],
    )
    _require_modbus_g1_control_mapping(
        ingress,
        config["generator"]["device_id"],
        dcems["control_point"],
        commander_port=commander_port,
    )
    before = {event.event_id for event in _events(ingress, "protocol write event")}
    session = _login(dcems)
    command_value = float(dcems["command_value_kw"])
    issued_at = datetime.now(UTC)

    # DCEMS Server actively issues the industrial control; the HTTP 200 is
    # only a source receipt, not evidence that the physical action succeeded.
    result = _api(
        os.environ[dcems["url_env"]],
        "/api/config/setParam",
        token=session,
        body={"param": {f"{dcems['device_id']}_{dcems['control_point']}": command_value}},
    )
    assert result.get("code") == "200", "DCEMS rejected control input"
    request_id = _request_id(before, ingress, issued_at=issued_at)
    settled = _settled(config["commander"], request_id)
    assert settled.request_id == request_id
    assert settled.state == "SUCCEEDED" and settled.io_settled, settled
    assert len(settled.commands) == 1
    command = settled.commands[0]
    assert command.state == "SUCCEEDED"
    assert command.outcome == "CONFIRMED_SUCCESS"
    assert command.io_settled
    assert command.command_id

    with grpc.insecure_channel(config["generator"]["endpoint"]) as channel:
        generator_api = generator_rpc.DataGeneratorServiceStub(channel)
        generation_id = running_generation
        execution = _await_applied(
            generator_api,
            generation_id,
            command.command_id,
            _inject_env(config["generator"]),
        )
    assert execution.state == "APPLIED" and execution.effective_step > 0, execution

    # DCEMS must re-acquire actual physical feedback; control web ACK and
    # Commander/DG acknowledgements are not accepted as measurement evidence.
    deadline = time.monotonic() + 90
    feedback: list[dict] = []
    while time.monotonic() < deadline:
        feedback = _dcems(
            {
                **dcems,
                "sql": _sql(dcems["feedback_sql"]),
            }
        )
        candidates = [
            item
            for item in feedback
            if item["time"] >= issued_at
            and math.isclose(
                item["value"],
                float(dcems["expected_feedback_w"]),
                rel_tol=0.02,
                abs_tol=2000.0,
            )
        ]
        if candidates:
            break
        time.sleep(2)
    else:
        pytest.fail("DCEMS did not independently reacquire physical-model feedback")

    (evidence_dir / "dcems-real-control.json").write_text(
        json.dumps(
            {
                "source": "DCEMS actual /api/config/setParam",
                "dcems_device_id": dcems["device_id"],
                "control_point": dcems["control_point"],
                "control_value_kw": command_value,
                "control_entry_gateway": "gateway_g1",
                "execution_gateway": "gateway_g2",
                "gateway_request_id": request_id,
                "commander_command_id": command.command_id,
                "commander_state": settled.state,
                "commander_outcome": command.outcome,
                "dg_generation_id": generation_id,
                "dg_effective_step": execution.effective_step,
                "feedback_count": len(feedback),
                "feedback_after_issued": [
                    {
                        "time": item["time"].isoformat(),
                        "value": item["value"],
                        "quality": item["quality"],
                    }
                    for item in feedback
                    if item["time"] >= issued_at
                ],
                "web_ack_as_execution_proof": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
