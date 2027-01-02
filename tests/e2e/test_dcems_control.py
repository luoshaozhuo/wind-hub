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
from typing import Any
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
from tests.e2e.test_three_exit import _dcems, _DcemsWindow, _matching, _sql, _truth

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _metadata(token_env: str) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {require_token(token_env)}"),)


def _input_metadata(token_env: str, timeout_s: int) -> tuple[tuple[str, str], ...]:
    """Bind each Gateway model input to the same UTC budget as its RPC."""
    deadline = time.time_ns() + timeout_s * 1_000_000_000
    return (*_metadata(token_env), ("x-windhub-expires-ns", str(deadline)))


def _inject_env(generator_config: dict[str, Any]) -> str:
    """Authorized model-input credential (variables_update), never the lifecycle one."""
    return str(generator_config.get("inject_token_env") or generator_config["token_env"])


def _api(url: str, path: str, *, token: str | None = None, body: object = None) -> dict[str, Any]:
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


def _login(config: dict[str, Any]) -> str:
    user = os.environ[config["username_env"]]
    password = os.environ[config["password_env"]]
    now = str(int(time.time() * 1000))
    header = base64.b64encode(f"{now}/{user}/{password}".encode()).decode("ascii")
    reply = _api(os.environ[config["url_env"]], "/api/login?" + urlencode({"auth": header}))
    assert reply.get("code") == "200", "real DCEMS login rejected isolated test user"
    token = reply["data"]
    assert isinstance(token, dict) and token
    return str(next(iter(token)))


def _events(config: dict[str, Any], filter_text: str) -> list[common.Event]:
    """固定查询上界，避免轮询期间新增事件推动分页偏移。"""
    request = common.GetEventsRequest(page_size=500, filter=filter_text)
    request.to_time.FromDatetime(datetime.now(UTC))
    events: list[common.Event] = []
    tokens: set[str] = set()
    with grpc.insecure_channel(config["endpoint"]) as channel:
        rpc = common_rpc.CommonServiceStub(channel)
        while True:
            result = rpc.GetEvents(request, metadata=_metadata(config["token_env"]), timeout=10)
            events.extend(result.events)
            token = result.next_page_token
            if not token:
                return events
            assert token not in tokens and len(tokens) < 32, "G1 event pagination did not converge"
            tokens.add(token)
            request.page_token = token


def _require_active_control_hash(
    expected_hash: str, ingress: dict[str, Any], commander_config: dict[str, Any]
) -> None:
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
    gateway_container: dict[str, Any],
    commander_container: dict[str, Any],
    project: str,
    query_token_env: str,
) -> None:
    """比对隔离容器中的实际成对令牌，不记录任何令牌原文。"""
    gateway = docker_inspect(
        gateway_container["container"], gateway_container.get("project", project)
    )
    commander_state = docker_inspect(
        commander_container["container"], commander_container.get("project", project)
    )

    def credential(state: dict[str, Any], name: str) -> str:
        entries = [
            item.split("=", 1)[1] for item in state["Config"]["Env"] if item.startswith(name + "=")
        ]
        assert (
            len(entries) == 1 and len(entries[0]) >= 32
        ), f"BLOCKED: isolated container credential {name} is not provisioned"
        if not isinstance(entries[0], str):
            raise AssertionError("Invalid credential type")
        return entries[0]

    source = credential(gateway, "WIND_HUB_COMMANDER_GATEWAY_TOKEN")
    target = credential(commander_state, "WIND_HUB_COMMANDER_GATEWAY_TOKEN")
    test_caller = require_token(query_token_env)
    assert hmac.compare_digest(source, target) and hmac.compare_digest(
        source, test_caller
    ), "BLOCKED: G1 outbound / Commander inbound / test gateway-query tokens differ"


def _require_commander_gateway_query(
    config: dict[str, Any], device_id: str, expected_hash: str
) -> int:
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
    assert (
        device.device_id == device_id and device.revision == expected_hash
    ), "BLOCKED: Gateway caller cannot read the current Commander target"
    assert device.availability == "CONFIGURED", (
        f"BLOCKED: Commander target {device_id} availability={device.availability} "
        f"revision={device.revision}"
    )
    assert 1 <= current.service.port <= 65535
    return int(current.service.port)


def _require_modbus_g1_control_mapping(
    ingress: dict[str, Any],
    target_device_id: str,
    control_point: str,
    *,
    commander_port: int,
    expected_hash: str,
) -> tuple[str, str]:
    """Verify actual G1 DTO serves Modbus and routes its command to the PLC identity."""
    with grpc.insecure_channel(ingress["endpoint"]) as channel:
        response = common_rpc.CommonServiceStub(channel).GetConfig(
            common.Empty(), metadata=_metadata(ingress["token_env"]), timeout=10
        )
    assert response.config_hash == expected_hash, "G1 active configuration changed"
    dto = config_pb.GatewayRuntimeConfig()
    assert response.applied_config.Unpack(dto), "BLOCKED: G1 has no active Gateway DTO"
    tasks = [task for task in dto.tasks if task.id == ingress["gateway_id"]]
    assert (
        len(tasks) == 1 and tasks[0].effective_enabled
    ), "BLOCKED: active G1 control task is missing"
    task = tasks[0]
    devices = [device for device in dto.devices if device.device_id == task.device_id]
    assert (
        len(devices) == 1 and devices[0].protocol == "modbus"
    ), "BLOCKED: DCEMS G1 must serve Modbus independently of PLC protocol"
    table = next(
        (item for item in dto.point_tables if item.table_name == devices[0].point_table_name),
        None,
    )
    assert table is not None and table.protocol == "modbus"
    if control_point == "ctrlActPow":
        points = [p for p in table.points if p.point_name == control_point]
        assert len(points) == 1 and points[0].raw_dtype == "float32"
        address = {f.column: decode_scalar(f.value) for f in points[0].protocol_address_fields}
        assert (
            address["slave_id"],
            address["register_type"],
            address["address"],
            address["count"],
        ) == (
            1,
            "holding",
            41557,
            2,
        ), "BLOCKED: G1 control point differs from the DCEMS Modbus mapping"
    controls = {field.column: decode_scalar(field.value) for field in task.control_parameters}
    settings = json.loads(controls["control"])
    assert settings["enabled"] is True, "G1 forwarding disabled"
    remote = settings["target"]["endpoint"]
    assert isinstance(remote, str) and remote.rpartition(":")[2] == str(
        commander_port
    ), "BLOCKED: G1 Commander target port differs from the active Commander listener"
    assert (
        settings["target"]["token_env"] == "WIND_HUB_COMMANDER_GATEWAY_TOKEN"
    ), "BLOCKED: G1 control must use its dedicated Commander Gateway identity"
    matches = [
        mapping for mapping in settings["mappings"] if mapping["variable_id"] == control_point
    ]
    assert len(matches) == 1, "BLOCKED: G1 command register has no unique mapping"
    target = matches[0]
    assert (
        target.get("target_device_id") or task.device_id
    ) == target_device_id, "BLOCKED: G1 control mapping targets the wrong physical PLC"
    assert target["target_point_id"]
    return target_device_id, target["target_point_id"]


def _route(config: dict[str, Any], point: str) -> tuple[str, str]:
    expected = config["configuration"]["expected_config_hash"]
    device = config["generator"]["device_id"]
    port = _require_commander_gateway_query(config["commander"], device, expected)
    return _require_modbus_g1_control_mapping(
        config["gateway_g1"], device, point, commander_port=port, expected_hash=expected
    )


def _verify_route(result: commander.GetRequestResultResponse, route: tuple[str, str]) -> None:
    assert len(result.commands) == 1, "expected exactly one command per Gateway write"
    item = result.commands[0]
    assert (item.device_id, item.point_id) == route, "Commander target differs from G1 mapping"


def _new_requests(
    events: list[common.Event], gateway_id: str, point: str, before: set[str], since: datetime
) -> list[str]:
    """只关联同一 G1 任务和变量。缺少来源的旧证据不能用于证明零写入。"""
    assert gateway_id and point
    marker = " protocol write event "
    ids: set[str] = set()
    for event in events:
        if event.event_id in before or "protocol write event " not in event.message:
            continue
        assert event.source and event.HasField("timestamp"), "incomplete G1 write identity"
        if event.source != gateway_id or event.timestamp.ToDatetime(tzinfo=UTC) < since:
            continue
        variable, sep, request_id = event.message.rpartition(marker)
        assert sep and variable.startswith("variable=") and request_id, "unscoped G1 write"
        name = json.loads(variable.removeprefix("variable="))
        assert isinstance(name, str) and name, "missing G1 variable"
        if name == point:
            ids.add(request_id)
    return sorted(ids)


def _request_id(
    before: set[str], config: dict[str, Any], *, issued_at: datetime, point: str
) -> str:
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        found = _new_requests(
            _events(config, "protocol write event"), config["gateway_id"], point, before, issued_at
        )
        if found:
            assert len(found) == 1, f"ambiguous G1 writes for {point}: {found}"
            return found[0]
        time.sleep(0.25)
    rejected = [
        event.message
        for event in _events(config, "write rejected ")
        if event.source == config["gateway_id"]
        and event.error_code == "WRITE_REJECTED"
        and event.HasField("timestamp")
        and event.timestamp.ToDatetime(tzinfo=UTC) >= issued_at
    ]
    raise AssertionError(
        f"no G1 capture for {config['gateway_id']}/{point}, "
        f"candidate task rejections={rejected[-8:]}"
    )


def _command_evidence(result: commander.GetRequestResultResponse) -> dict[str, Any]:
    """保留每条命令的错误码，不向报告写入可能含凭据的异常原文。"""
    return {
        "request_id": result.request_id,
        "state": result.state,
        "io_settled": result.io_settled,
        "commands": [
            {
                "command_id": item.command_id,
                "device": item.device_id,
                "point": item.point_id,
                "state": item.state,
                "outcome": item.outcome,
                "error_code": item.error_code,
                "io_settled": item.io_settled,
                "updated_at": item.updated_at.ToJsonString()
                if item.HasField("updated_at")
                else None,
            }
            for item in result.commands
        ],
    }


def _settled(
    config: dict[str, Any], request_id: str, *, ingress: dict[str, Any] | None = None
) -> commander.GetRequestResultResponse:
    # 有明确接纳前拒绝时该请求不会产生 Commander 日志。仍按失败裁决，
    # 保留原请求身份和拒绝类别，不用其他点或后续写入补证。
    if ingress is not None:
        for event in _events(ingress, "forward REJECTED:"):
            prefix = f"forward REJECTED: {request_id} reason=not admitted StatusCode."
            if event.source == ingress["gateway_id"] and event.message.startswith(prefix):
                code = event.message.removeprefix(prefix)
                if code in {
                    "FAILED_PRECONDITION",
                    "INVALID_ARGUMENT",
                    "PERMISSION_DENIED",
                    "RESOURCE_EXHAUSTED",
                }:
                    raise AssertionError(
                        f"G1 request {request_id} rejected before admission ({code})"
                    )
    try:
        return _query_settled(config["endpoint"], request_id, config["gateway_query_token_env"])
    except AssertionError as failure:
        if ingress is None:
            raise
        records = []
        for event in _events(ingress, "forward "):
            prefix, _, details = event.message.partition(": ")
            if (
                event.source == ingress["gateway_id"]
                and prefix.startswith("forward ")
                and details.partition(" ")[0] == request_id
            ):
                reason = details.partition(" reason=")[2]
                # 仅记录已知的转发状态及 RPC 分类，原始报错可能包含授权信息。
                category = next(
                    (code.name for code in grpc.StatusCode if f"StatusCode.{code.name}" in reason),
                    "",
                )
                records.append(
                    (event.error_code, category, reason.startswith("device revision unavailable"))
                )
        raise AssertionError(
            f"{failure}; G1={ingress['gateway_id']} forward(state,rpc,revision_failure)={records}"
        ) from failure


def _power_feedback(dcems: dict[str, Any], *, since: datetime) -> list[dict[str, Any]]:
    """以 SQL 结果单位为准。已在 SQL 转成 W 的回采值不得二次放大。"""
    unit = dcems.get("feedback_sql_unit", "W")
    if unit not in ("W", "kW"):
        raise ValueError("feedback_sql_unit must be W or kW")
    rows = _dcems(
        {
            **dcems,
            "sql": _sql(dcems["feedback_sql"]),
            "measurement_point_id": dcems.get("feedback_point") or dcems["measurement_point_id"],
        },
        since=since,
    )
    return [{**item, "value": item["value"] * (1000 if unit == "kW" else 1)} for item in rows]


def _verified_feedback(
    dcems: dict[str, Any],
    source: dict[str, Any],
    generation: str,
    route: tuple[str, str],
    step: int,
    issued: datetime,
    command_kw: float,
    timeout: float,
) -> list[dict[str, Any]]:
    """逐步验证目标倍率和实际执行，再将厂商反馈与同一设备的独立录制值对齐。"""
    assert route[0] == source["device_id"] == dcems["source_device_id"]
    assert source["point_id"] == dcems["source_point_id"]
    assert math.isfinite(command_kw) and 0 < timeout <= 180
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        settings = _truth(
            {**source, "point_id": route[1]}, generation, issued, with_sequence=True, execution=True
        )
        hits = [row for row in settings if row["sequence"] == step]
        if hits:
            assert len(hits) == 1 and hits[0]["value"] == command_kw * 1000
            readings = _truth(source, generation, issued, with_sequence=True)
            feedback = _power_feedback(dcems, since=issued)
            if any(
                sample["sequence"] >= step
                and row["time"] >= max(issued, hits[0]["time"])
                and abs((row["time"] - sample["time"]).total_seconds()) <= 3
                and math.isclose(row["value"], sample["value"], rel_tol=0.005, abs_tol=1e-6)
                for row in feedback
                for sample in readings
            ):
                return feedback
        time.sleep(1)
    raise AssertionError("missing exact applied setpoint or independent DCEMS measured feedback")


def _query_settled(
    endpoint: str, request_id: str, token_env: str
) -> commander.GetRequestResultResponse:
    """按原提交者身份查结算结果，绝不重新提交命令。"""
    with grpc.insecure_channel(endpoint) as channel:
        rpc = commander_rpc.CommanderServiceStub(channel)
        deadline = time.monotonic() + 35
        last_state = "NOT_FOUND"
        while time.monotonic() < deadline:
            # Gateway 事件可能先于 Commander 持久化。仅重查原请求，禁止重发控制。
            try:
                result = rpc.GetRequestResult(
                    commander.GetRequestResultRequest(request_id=request_id),
                    metadata=_metadata(token_env),
                    timeout=min(10, max(0.01, deadline - time.monotonic())),
                )
            except grpc.RpcError as exc:
                if exc.code() != grpc.StatusCode.NOT_FOUND:
                    raise
                last_state = "NOT_FOUND"
                time.sleep(0.25)
                continue
            assert result.request_id == request_id, "Commander request identity changed"
            last_state = result.state
            if result.state in {
                "SUCCEEDED",
                "FAILED",
                "UNKNOWN",
                "INTERRUPTED",
                "NOT_SENT",
                "PARTIAL",
            }:
                return result
            time.sleep(0.25)
    raise AssertionError(f"Commander request {request_id} did not settle, last state={last_state}")


def _device_event(gateway: dict[str, Any], item: commander.GetCommandResultResponse) -> str:
    """隔离联调场只读设备侧记录。不能将 Commander 的命令标识当作 PLC 载荷。"""
    assert item.point_id and item.HasField("dispatched_at") and item.HasField("updated_at")
    start = item.dispatched_at.ToDatetime(tzinfo=UTC)
    end = item.updated_at.ToDatetime(tzinfo=UTC)
    assert start <= end
    events = [
        e
        for e in _events(gateway, "protocol write event")
        if e.HasField("timestamp") and e.timestamp.ToDatetime(tzinfo=UTC) <= end
    ]
    task = gateway.get("task_id")
    # 同机联调要求唯一点位、唯一写入时间窗。多设备同名点无法消歧时拒绝认定。
    hits = [
        event_id
        for e in events
        if e.source and (not task or e.source == task)
        for event_id in _new_requests([e], e.source, item.point_id, set(), start)
    ]
    assert len(hits) == 1, f"missing or ambiguous device writes for {item.point_id}: {hits}"
    return hits[0]


def _await_applied(
    stub: generator_rpc.DataGeneratorServiceStub,
    generation_id: str,
    input_id: str,
    token_env: str,
    *,
    allow_overwrite: bool = False,
) -> generator.GetInputExecutionResponse:
    deadline = time.monotonic() + 25
    last: generator.GetInputExecutionResponse | None = None
    request = generator.GetInputExecutionRequest(generation_id=generation_id, request_id=input_id)
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            last = stub.GetInputExecution(
                request, metadata=_metadata(token_env), timeout=min(remaining, 10.0)
            )
        except grpc.RpcError as exc:
            if exc.code() != grpc.StatusCode.NOT_FOUND:
                raise
            time.sleep(0.2)
            continue
        assert last.request_id == input_id, last
        if last.state == "APPLIED" or (allow_overwrite and last.state == "OVERWRITTEN"):
            assert last.effective_step > 0
            return last
        assert last.state == "PENDING", last
        time.sleep(0.2)
    raise AssertionError(f"DG did not physically apply {input_id}: {last}")


@pytest.fixture
def running_generation(live_e2e: dict[str, Any]) -> Iterator[str]:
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
        try:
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
                metadata=_input_metadata(_inject_env(config), 20),
                timeout=20,
            )
            assert accepted.accepted and accepted.request_id == mode_request, accepted
            _await_applied(api, started.generation_id, mode_request, _inject_env(config))
            yield started.generation_id
        finally:
            stopped = api.StopGeneration(
                generator.StopGenerationRequest(generation_id=started.generation_id),
                metadata=_metadata(config["token_env"]),
                timeout=20,
            )
            assert stopped.accepted, stopped


def _wait_single_ready(config: dict[str, Any], generation: str, evidence: Path) -> None:
    """只读确认两次递进的同代测量，避免在通信尚未建立时提交唯一一次控制。"""
    vendor = config["dcems"]
    source = config["generator"]
    assert source["device_id"] == vendor["source_device_id"]
    assert source["point_id"] == vendor["source_point_id"]
    start = datetime.now(UTC)
    deadline = time.monotonic() + 100
    window = _DcemsWindow(evidence)
    previous: tuple[datetime, datetime] | None = None
    while time.monotonic() < deadline:
        rows = _dcems(vendor, since=start, transition=window)
        if previous and window.last_invalid and window.last_invalid >= previous[0]:
            previous = None
        if rows:
            latest = max(rows, key=lambda r: r["time"])
            now = datetime.now(UTC)
            if 0 <= (now - latest["time"]).total_seconds() <= 3 and (
                previous is None or latest["time"] > previous[0]
            ):
                truth = _truth(source, generation, start)
                match = max(
                    (
                        row["time"]
                        for row in truth
                        if start <= row["time"] <= now
                        and _matching([row], [latest], seconds=3, relative=0.005)
                    ),
                    default=None,
                )
                if match is not None:
                    if previous and match > previous[1] and time.monotonic() <= deadline:
                        return
                    if not previous:
                        previous = latest["time"], match
        time.sleep(0.25)
    raise AssertionError("DCEMS did not establish fresh same-generation feedback before command")


def test_real_dcems_command_produces_generator_execution_and_return_feedback(
    live_e2e: dict[str, Any], evidence_dir: Path, running_generation: str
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
    route = _route(config, dcems["control_point"])
    _wait_single_ready(config, running_generation, evidence_dir / "single-ready.jsonl")
    session = _login(dcems)
    before = {event.event_id for event in _events(ingress, "protocol write event")}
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
    request_id = _request_id(before, ingress, issued_at=issued_at, point=dcems["control_point"])
    settled = _settled(config["commander"], request_id, ingress=ingress)
    _verify_route(settled, route)
    assert settled.request_id == request_id
    assert settled.state == "SUCCEEDED" and settled.io_settled, _command_evidence(settled)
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
            _device_event(config["gateway_g2"], command),
            _inject_env(config["generator"]),
        )
    assert execution.state == "APPLIED" and execution.effective_step > 0, execution

    # DCEMS must re-acquire actual physical feedback; control web ACK and
    # Commander/DG acknowledgements are not accepted as measurement evidence.
    feedback = _verified_feedback(
        dcems,
        config["generator"],
        generation_id,
        route,
        execution.effective_step,
        issued_at,
        command_value,
        90,
    )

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
                "device_event_id": execution.request_id,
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
