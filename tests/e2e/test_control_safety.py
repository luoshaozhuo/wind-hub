"""D10 real DCEMS control safety: arbitration, stale ingress, ACK and licensing."""

from __future__ import annotations

import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import commander_pb2 as commander
from contracts import commander_pb2_grpc as commander_rpc
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.e2e.conftest import docker_inspect
from tests.e2e.test_dcems_control import (
    _api,
    _await_applied,
    _command_evidence,
    _events,
    _inject_env,
    _login,
    _metadata,
    _new_requests,
    _request_id,
    _route,
    _settled,
    _verify_route,
    running_generation,
)
from tests.e2e.test_recovery import _docker, _recover
from tests.e2e.test_three_exit import _dcems, _sql

# running_generation 是跨模块 pytest fixture：导入即在本模块注册，供参数注入。
__all__ = ["running_generation"]

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _write(dcems: dict[str, Any], token: str, point: str, value: float) -> dict[str, Any]:
    response = _api(
        os.environ[dcems["url_env"]],
        "/api/config/setParam",
        token=token,
        body={"param": {f"{dcems['device_id']}_{point}": value}},
    )
    assert isinstance(response, dict)
    return response


def _ingress_times(
    events: list[Any], gateway_id: str, point: str, baseline: set[str], since: datetime
) -> dict[str, str]:
    """按实际 G1 时标关联请求，不能把 UUID 排序当作先后顺序。"""
    times: dict[str, str] = {}
    for event in events:
        for identity in _new_requests([event], gateway_id, point, baseline, since):
            stamp = event.timestamp.ToDatetime(tzinfo=UTC).isoformat(timespec="microseconds")
            times[identity] = min(stamp, times.get(identity, stamp))
    return times


def _concurrent_requests(
    gateway: dict[str, Any], baseline: set[str], issued_at: datetime, point: str
) -> dict[str, str]:
    deadline = time.monotonic() + 40
    seen: dict[str, str] = {}
    while time.monotonic() < deadline:
        page = _ingress_times(
            _events(gateway, "protocol write event"),
            gateway["gateway_id"],
            point,
            baseline,
            issued_at,
        )
        for identity, stamp in page.items():
            seen[identity] = min(stamp, seen.get(identity, stamp))
        if len(seen) >= 2:
            break
        time.sleep(0.5)
    return dict(sorted(seen.items(), key=lambda item: item[1]))


def _actual_feedback(
    dcems: dict[str, Any], spec: dict[str, Any], since: datetime
) -> list[dict[str, Any]]:
    rows = _dcems(
        {
            **dcems,
            "sql": _sql(spec["sql"]),
            "device_id": spec["dcems_device_id"],
            "measurement_point_id": spec["dcems_point_id"],
            "source_device_id": spec["source_device_id"],
            "source_point_id": spec["source_point_id"],
        }
    )
    return [row for row in rows if row["time"] >= since]


def test_ctrl07_concurrent_dcems_issuance_obeys_fencing_and_identity(
    live_e2e: dict[str, Any],
    evidence_dir: Path,
    running_generation: str,
) -> None:
    config = live_e2e
    case = config["control_safety"]["CTRL-07"]
    dcems = config["dcems"]
    gateway = config["gateway_g1"]
    for role in ("gateway_g1", "commander", "generator"):
        docker_inspect(config[role]["container"], config["business_project"])
    token = _login(dcems)
    baseline = {e.event_id for e in _events(gateway, "protocol write event")}
    assert (
        len(case["commands"]) == 2
        and case["commands"][0]["point"] == (case["commands"][1]["point"])
    )
    assert case["commands"][0]["value"] != case["commands"][1]["value"]
    point = case["commands"][0]["point"]
    route = _route(config, point)
    issued_at = datetime.now(UTC)
    with ThreadPoolExecutor(max_workers=2) as executor:
        attempts = [
            executor.submit(
                _write,
                dcems,
                token,
                item["point"],
                float(item["value"]),
            )
            for item in case["commands"]
        ]
        responses: list[dict[str, Any] | None] = []
        for task in attempts:
            try:
                responses.append(task.result(timeout=20))
            except TimeoutError:
                # 写入结果未知，禁止重发，继续收集两路执行证据。
                responses.append(None)

    ingress_times = _concurrent_requests(gateway, baseline, issued_at, point)
    requests = list(ingress_times)
    proof = evidence_dir / "ctrl07-execution.json"
    evidence: dict[str, Any] = {
        "requests": requests,
        "generation": running_generation,
        "issued_at": issued_at.isoformat(),
        "ingress_times": ingress_times,
        "timeouts": [i for i, response in enumerate(responses) if response is None],
    }
    proof.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    assert requests, "no real OEM command reached the industrial Gateway1 ingress"
    outcomes = [
        _settled(config["commander"], request_id, ingress=gateway) for request_id in requests
    ]
    evidence["receipts"] = [_command_evidence(outcome) for outcome in outcomes]
    proof.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    for outcome in outcomes:
        _verify_route(outcome, route)
    applied_commands = [
        command
        for outcome in outcomes
        for command in outcome.commands
        if command.state == "SUCCEEDED" and command.outcome == "CONFIRMED_SUCCESS"
    ]
    # 失败也须保存两次实际请求及 DG 执行步，区分先后执行和同一步重复执行。
    records: list[dict[str, Any]] = []
    evidence["commands"] = records
    owners = {
        command.command_id: outcome.request_id
        for outcome in outcomes
        for command in outcome.commands
    }
    assert len(owners) == len(outcomes) and "" not in owners, "missing or reused command identity"
    for command in applied_commands:
        records.append(
            {
                "command_id": command.command_id,
                "request_id": owners[command.command_id],
                "device_id": command.device_id,
                "point_id": command.point_id,
                "settled": command.io_settled,
                "updated_at": command.updated_at.ToJsonString(),
            }
        )
    proof.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    with grpc.insecure_channel(config["generator"]["endpoint"]) as channel:
        rpc = dg_rpc.DataGeneratorServiceStub(channel)
        for record in records:
            result = _await_applied(
                rpc, running_generation, record["command_id"], _inject_env(config["generator"])
            )
            record["effective_step"] = result.effective_step
            proof.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    steps = [record["effective_step"] for record in records]
    evidence["same_execution_step"] = len(steps) != len(set(steps))
    proof.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    assert len(applied_commands) <= int(
        case["max_applied"]
    ), "applied count exceeds manifest max_applied; inspect ingress and DG steps"
    assert applied_commands, "both actual DCEMS commands failed without recovery"
    assert all(command.io_settled for command in applied_commands)

    assert not evidence["timeouts"], "incomplete DCEMS responses, see execution evidence"
    assert len(requests) <= len(attempts), "unexpected additional ingress writes"
    feedback = _actual_feedback(dcems, case["feedback"], issued_at)
    assert feedback, "no independent OEM physical feedback after arbitration"
    assert any(
        float(case["expected_lower"]) <= item["value"] <= float(case["expected_upper"])
        for item in feedback
    )
    (evidence_dir / "ctrl07-fencing.json").write_text(
        json.dumps(
            {
                "source": "real OEM concurrent Web commands",
                "attempts": len(responses),
                "gateway_request_ids": requests,
                "command_ids": [x.command_id for x in applied_commands],
                "feedback_count": len(feedback),
                "first_feedback_at": feedback[0]["time"].isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def _outage_results(
    config: dict[str, Any], generation: str, requests: list[str]
) -> list[dict[str, Any]]:
    """仅查原请求。即使执行被拒，恢复后的目标写入仍触发原失败判据。"""
    if not requests:
        return []
    target = config["commander"]
    source = config["generator"]
    results: list[dict[str, Any]] = []
    with (
        grpc.insecure_channel(target["endpoint"]) as channel,
        grpc.insecure_channel(source["endpoint"]) as inputs,
    ):
        commands = commander_rpc.CommanderServiceStub(channel)
        generator = dg_rpc.DataGeneratorServiceStub(inputs)
        deadline = time.monotonic() + 10
        for identity in requests:
            if time.monotonic() >= deadline:
                results.append({"request_id": identity, "query": "NOT_RUN"})
                continue
            record: dict[str, Any] = {"request_id": identity}
            results.append(record)
            try:
                result = commands.GetRequestResult(
                    commander.GetRequestResultRequest(request_id=identity),
                    metadata=_metadata(target["gateway_query_token_env"]),
                    timeout=2,
                )
                assert result.request_id == identity
                record.update(_command_evidence(result))
            except grpc.RpcError as exc:
                record["query"] = exc.code().name
                continue
            for item in record["commands"]:
                try:
                    execution = generator.GetInputExecution(
                        dg.GetInputExecutionRequest(
                            generation_id=generation, request_id=item["command_id"]
                        ),
                        metadata=_metadata(_inject_env(source)),
                        timeout=2,
                    )
                    assert execution.request_id == item["command_id"]
                    item["dg_state"] = execution.state
                    item["effective_step"] = execution.effective_step
                except grpc.RpcError as exc:
                    item["dg_query"] = exc.code().name
    return results


def test_ctrl08_paused_gateway_cannot_apply_stale_oem_write(
    live_e2e: dict[str, Any],
    running_generation: str,
    evidence_dir: Path,
) -> None:
    config = live_e2e
    case = config["control_safety"]["CTRL-08"]
    dcems = config["dcems"]
    gateway = config["gateway_g1"]
    container = gateway["container"]
    project = config["business_project"]
    docker_inspect(container, project)
    token = _login(dcems)
    route = _route(config, case["point"])
    baseline = _events(gateway, "")
    assert baseline, "BLOCKED: no G1 history anchor for stale write observation"
    anchor = baseline[0].event_id
    prior = {event.event_id for event in baseline}
    hold = int(case["outage_hold_seconds"])
    watch = int(case["stale_expiration_seconds"])
    assert hold > 0 and watch > 0 and anchor
    response = None
    try:
        _docker("pause", container)
        assert docker_inspect(container, project)["State"]["Paused"]
        issued_at = datetime.now(UTC)
        try:
            response = _write(dcems, token, case["point"], float(case["value"]))
        except TimeoutError:
            # 不重发不确定写入，仍执行恢复后陈旧命令检查。
            response = None
        api_finished_at = datetime.now(UTC)
        time.sleep(hold)
    finally:
        resume_requested_at = datetime.now(UTC)
        _recover(container, project)
    recovered_at = datetime.now(UTC)
    # 整个观察窗口必须可追溯到暂停前的事件。重启或环形缓冲覆盖不能证明零写入。
    time.sleep(watch)
    events = _events(gateway, "")
    writes = [
        event
        for event in events
        if event.event_id not in prior and "protocol write event " in event.message
    ]
    requests = _new_requests(writes, gateway["gateway_id"], case["point"], prior, issued_at)
    retained = any(event.event_id == anchor for event in events)
    target_ids = set(requests)
    forwards = []
    for event in events:
        if event.source == gateway["gateway_id"] and event.message.startswith("forward "):
            request_id = event.message.partition(": ")[2].split(" ", 1)[0]
            if request_id in target_ids:
                forwards.append(
                    {
                        "request_id": request_id,
                        "state": event.error_code,
                        "timestamp": event.timestamp.ToJsonString()
                        if event.HasField("timestamp")
                        else None,
                    }
                )
    (evidence_dir / "ctrl08-ingress.json").write_text(
        json.dumps(
            {
                "generation": running_generation,
                "issued_at": issued_at.isoformat(),
                "gateway_id": gateway["gateway_id"],
                "variable": case["point"],
                "target": route,
                "recovered_at": recovered_at.isoformat(),
                "history_retained": retained,
                "api_finished_at": api_finished_at.isoformat(),
                "resume_requested_at": resume_requested_at.isoformat(),
                "ingress_times": _ingress_times(
                    writes, gateway["gateway_id"], case["point"], prior, issued_at
                ),
                "receipts": _outage_results(config, running_generation, requests),
                "api_code": response.get("code") if response is not None else "TIMEOUT",
                "all_new_writes": len(writes),
                "target_request_ids": requests,
                "forward_states": forwards,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    assert not requests, f"post-outage write on the tested G1 target: {requests}"
    assert retained, "BLOCKED: incomplete G1 history after outage"
    assert _route(config, case["point"]) == route, "G1 route changed during outage"
    assert response is not None and response.get("code") == "200", "DCEMS write not acknowledged"


def test_ctrl09_command_receipt_cannot_claim_unexecuted_physical_input(
    live_e2e: dict[str, Any],
    running_generation: str,
) -> None:
    config = live_e2e
    case = config["control_safety"]["CTRL-09"]
    dcems = config["dcems"]
    gateway = config["gateway_g1"]
    generator = config["generator"]
    container = generator["container"]
    project = config["business_project"]
    docker_inspect(container, project)
    token = _login(dcems)
    prior = {event.event_id for event in _events(gateway, "protocol write event")}
    route = _route(config, case["point"])
    try:
        _docker("pause", container)
        assert docker_inspect(container, project)["State"]["Paused"]
        issued_at = datetime.now(UTC)
        try:
            response = _write(dcems, token, case["point"], float(case["value"]))
        except TimeoutError:
            response = None
        request_id = _request_id(prior, gateway, issued_at=issued_at, point=case["point"])
        outcome = _settled(config["commander"], request_id, ingress=gateway)
        _verify_route(outcome, route)
        assert outcome.state != "SUCCEEDED" and all(
            item.outcome != "CONFIRMED_SUCCESS" and item.state != "SUCCEEDED"
            for item in outcome.commands
        ), "Commander confirmed an unexecuted physical command"
        assert response is not None, "DCEMS timed out, receipt checked without retry"
    finally:
        _recover(container, project)


def test_ctrl10_actual_vendor_license_database_and_server_are_live(
    live_e2e: dict[str, Any],
    evidence_dir: Path,
) -> None:
    dcems = live_e2e["dcems"]
    docker_inspect(dcems["db_container"], dcems["compose_project"])
    docker_inspect(dcems["server_container"], dcems["compose_project"])
    token = _login(dcems)
    assert len(token) >= 8
    # Read-only scalar query has to be supplied for the actual vendor schema.
    license_sql = _sql(live_e2e["control_safety"]["CTRL-10"]["license_sql"])
    password = os.environ[dcems["db_password_env"]]
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-e",
            "PGPASSWORD",
            dcems["db_container"],
            "psql",
            "-X",
            "-A",
            "-t",
            "-U",
            os.environ[dcems["user_env"]],
            "-d",
            dcems["database"],
            "-c",
            license_sql,
        ],
        env={**os.environ, "PGPASSWORD": password},
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert (
        result.stdout.strip() == (live_e2e["control_safety"]["CTRL-10"]["expected_license_state"])
    ), "actual DCEMS license is not valid for isolated E2E"
    (evidence_dir / "ctrl10-vendor-state.json").write_text(
        json.dumps(
            {
                "licensed": True,
                "vendor_server_authenticated": True,
                "vendor_db_container": dcems["db_container"],
                "vendor_server_container": dcems["server_container"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
