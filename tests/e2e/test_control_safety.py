"""D10 real DCEMS control safety: arbitration, stale ingress, ACK and licensing."""

from __future__ import annotations

import asyncio
import json
import math
import os
import struct
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

import grpc
import pytest

from contracts import commander_pb2 as commander
from contracts import commander_pb2_grpc as commander_rpc
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.e2e.conftest import docker_inspect
from tests.e2e.reconcile import execution_windows
from tests.e2e.test_dcems_control import (
    _api,
    _await_applied,
    _command_evidence,
    _device_event,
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
from tests.e2e.test_three_exit import _dcems, _sql, _truth

# running_generation 是跨模块 pytest fixture：导入即在本模块注册，供参数注入。
__all__ = ["running_generation"]

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reliability,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _observer_rows(path: Path) -> list[dict[str, Any]]:
    """只消费本次隔离运行目录内旁路观察器写完的 JSON 行。"""
    assert path.is_file() and not path.is_symlink(), f"BLOCKED: missing {path.name}"
    data = path.read_text(encoding="utf-8")
    if not data.endswith("\n"):
        data = data.rpartition("\n")[0]
    return [json.loads(line) for line in data.splitlines() if line.strip()]


async def _audit_window(
    config: dict[str, Any],
    anchor: tuple[str, int] | None = None,
    owners: set[str] | None = None,
    path: Path | None = None,
) -> tuple[str, int]:
    """按流创建时间和序列只读追踪本次命令，不创建消费者或改变 ACK。"""
    import nats

    source = config["nats"]
    stream = source["command_stream"]
    subject = source["command_subject"]
    client = await nats.connect(os.environ[source["url_env"]], allow_reconnect=False)
    try:
        js = client.jetstream()
        deadline = time.monotonic() + 5
        completed: set[str] = set()
        while True:
            info = await js.stream_info(stream)
            assert info.config.subjects == [subject] and info.created is not None
            generation = info.created.isoformat()
            last = info.state.last_seq
            if anchor is None:
                return generation, last
            assert path and owners
            assert generation == anchor[0], "Commander audit stream replaced"
            assert info.state.first_seq <= anchor[1] + 1 and last >= anchor[1], "audit gap"
            for seq in range(anchor[1] + 1, last + 1):
                msg = await js.get_msg(stream, seq=seq)
                assert msg.seq == seq and msg.subject == subject and msg.data
                row = json.loads(msg.data)
                if row["command_id"] not in owners:
                    continue
                assert row["event_id"] and (msg.headers or {}).get("Nats-Msg-Id") == row["event_id"]
                row["stream_sequence"] = seq
                row["stream_created"] = generation
                row = {
                    k: row[k]
                    for k in (
                        "stream_sequence",
                        "stream_created",
                        "event_id",
                        "command_id",
                        "event_type",
                        "occurred_at",
                        "state",
                        "outcome",
                        "request_id",
                        "caller_id",
                        "device_id",
                        "point_id",
                        "requested_value",
                    )
                    if k in row
                }
                with path.open("a", encoding="utf-8") as out:
                    out.write(json.dumps(row) + "\n")
                if row["event_type"] == "COMPLETED":
                    completed.add(row["command_id"])
            anchor = (generation, last)
            if owners <= completed or time.monotonic() >= deadline:
                return anchor
            await asyncio.sleep(0.1)
    finally:
        await client.close()


def _fifo_order(records: list[dict[str, Any]], events: list[dict[str, Any]]) -> list[str]:
    """以 Commander 受理时刻排序，逐条排除重复、交叠和执行倒序。"""
    assert len(records) == 2 and len({r["request_id"] for r in records}) == 2
    assert len({r["command_id"] for r in records}) == 2
    assert len({(r["device_id"], r["point_id"]) for r in records}) == 1
    ordered = []
    for record in records:
        rows = [e for e in events if e["command_id"] == record["command_id"]]
        times = []
        for state in ("ACCEPTED", "EXECUTING", "SUCCEEDED"):
            hits = [e for e in rows if e["state"] == state]
            assert len(hits) == 1, f"missing or repeated Commander {state}"
            event = hits[0]
            stamp = datetime.fromisoformat(event["occurred_at"])
            assert stamp.tzinfo is not None
            times.append(stamp)
            if state == "ACCEPTED":
                assert (
                    event["request_id"] == record["request_id"] and event["caller_id"] == "gateway"
                )
                assert (event["device_id"], event["point_id"]) == (
                    record["device_id"],
                    record["point_id"],
                )
            if state == "SUCCEEDED":
                assert event["outcome"] == "CONFIRMED_SUCCESS" and record["settled"]
        assert times[0] <= times[1] <= times[2]
        ordered.append((times, record))
    ordered.sort(key=lambda item: item[0][0])
    (first, left), (second, right) = ordered
    assert first[0] < second[0], "BLOCKED: ambiguous admission order"
    assert first[2] <= second[1], "overlapping or inverted execution"
    assert 0 < left["effective_step"] <= right["effective_step"], "invalid physical execution order"
    if left["effective_step"] == right["effective_step"]:
        assert (
            left.get("execution") == "OVERWRITTEN" and right.get("execution") == "APPLIED"
        ), "missing physical overwrite evidence"
    else:
        assert all(item.get("execution", "APPLIED") == "APPLIED" for item in (left, right))
    return [left["command_id"], right["command_id"]]


def _unchanged_target(
    steps: list[tuple[int, datetime, float]], issued: datetime, recovered: datetime
) -> None:
    """故障前最后一步至观察结束必须连续，目标设定值不允许短暂变化。"""
    before = [i for i, row in enumerate(steps) if row[1] < issued]
    assert (
        before and steps[-1][1] > recovered and any(issued <= row[1] < recovered for row in steps)
    ), "BLOCKED: incomplete DG outage window"
    start = before[-1]
    for prior, current in zip(steps[start:-1], steps[start + 1 :], strict=True):
        assert (
            prior[0] + 1 == current[0] and prior[1] < current[1]
        ), "BLOCKED: discontinuous DG execution"
        assert prior[2] == current[2], "unexpected DG setpoint change during outage"


def _paused_writes(
    rows: list[dict[str, Any]], case: dict[str, Any], issued: datetime, resume: datetime
) -> int:
    """核对由目标 G1 专属观察器取得的 FC16 寄存器及浮点值。"""
    words = struct.pack(">f", float(case["value"])).hex()
    return sum(
        1
        for row in rows
        if issued.timestamp() <= row["time"] < resume.timestamp()
        and row["function"] == 16
        and row["register"] == case["vendor_register"]
        and row["words"].lower() == words
    )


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


def _physical_writes(
    records: list[dict[str, Any]],
    audit: list[dict[str, Any]],
    commands: list[dict[str, Any]],
    samples: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """逐条核对 kW 入口、Commander 业务值 W 以及独立录制的对应 DG 步。"""
    observed = []
    targets = []
    for record in sorted(records, key=lambda item: item["effective_step"]):
        (event,) = [
            e for e in audit if e["command_id"] == record["command_id"] and e["state"] == "ACCEPTED"
        ]
        targets.append(float(event["requested_value"]))
        if record.get("execution") == "OVERWRITTEN":
            assert any(
                other.get("execution") == "APPLIED"
                and other["effective_step"] == record["effective_step"]
                for other in records
            )
            continue
        step = record["effective_step"]
        hits = [row for row in samples if row["sequence"] == step]
        assert len(hits) == 1, "missing or ambiguous DG setpoint"
        sample = hits[0]
        assert sample["value"] == float(event["requested_value"]), "wrong physical setpoint"
        observed.append(
            {
                "command_id": record["command_id"],
                "step": step,
                "time": sample["time"],
                "watts": sample["value"],
            }
        )
    assert observed and sorted(targets) == sorted(float(c["value"]) * 1000 for c in commands)
    return observed


def _final_feedback_bounds(case: dict[str, Any], watts: float) -> tuple[float, float]:
    """沿用清单绝对容差，按已核实的末笔生效值确定唯一反馈区间。"""
    low, high = float(case["expected_lower"]), float(case["expected_upper"])
    a, b = (float(command["value"]) * 1000 for command in case["commands"])
    assert all(math.isfinite(v) for v in (a, b, low, high))
    assert low <= high and high - low < abs(a - b), "ambiguous CTRL-07 feedback bands"
    assert (low + high) / 2 in (a, b), "unanchored CTRL-07 feedback band"
    assert watts in (a, b), "unknown final setpoint"
    half_width = (high - low) / 2
    return watts - half_width, watts + half_width


def _wait_feedback(
    dcems: dict[str, Any], case: dict[str, Any], since: datetime, deadline: float, path: Path
) -> list[dict[str, Any]]:
    """回采可能晚于两次快速写入，只认末条物理执行之后的独立反馈。"""
    samples: dict[datetime, dict[str, Any]] = {}
    while time.monotonic() < deadline:
        for item in _actual_feedback(dcems, case["feedback"], since):
            if item["time"] <= since:
                continue
            prior = samples.setdefault(item["time"], item)
            assert prior["value"] == item["value"], "conflicting OEM feedback"
        rows = [samples[t] for t in sorted(samples)]
        path.write_text(json.dumps(rows, default=str), encoding="utf-8")
        if time.monotonic() >= deadline:
            break
        if rows and float(case["expected_lower"]) <= rows[-1]["value"] <= float(
            case["expected_upper"]
        ):
            return rows
        time.sleep(min(0.5, max(0, deadline - time.monotonic())))
    raise AssertionError("no in-range independent OEM feedback after final DG execution")


def test_ctrl07_concurrent_dcems_issuance_obeys_fencing_and_identity(
    live_e2e: dict[str, Any],
    evidence_dir: Path,
    running_generation: str,
) -> None:
    config = live_e2e
    case = config["control_safety"]["CTRL-07"]
    assert "max_applied" not in case, "BLOCKED: obsolete CTRL-07 manifest"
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
    timeout = float(case["feedback_timeout_s"])
    assert 0 < timeout < float("inf")
    bands = {
        watts: _final_feedback_bounds(case, watts)
        for watts in (float(item["value"]) * 1000 for item in case["commands"])
    }
    point = case["commands"][0]["point"]
    assert point == "ctrlActPow" and case["feedback"]["dcems_point_id"] == "emsPowAct"
    assert case["feedback"]["dcems_device_id"] == dcems["device_id"]
    route = _route(config, point)
    assert case["feedback"]["source_device_id"] == route[0]
    assert case["feedback"]["source_point_id"] == "sim_active_power__wtg_sim"
    audit_anchor = asyncio.run(_audit_window(config))
    end = time.monotonic() + timeout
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
                "device_event_id": _device_event(config["gateway_g2"], command),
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
                rpc,
                running_generation,
                record["device_event_id"],
                _inject_env(config["generator"]),
                allow_overwrite=True,
            )
            assert result.state in {"APPLIED", "OVERWRITTEN"} and result.effective_step > 0
            record["execution"] = result.state
            record["effective_step"] = result.effective_step
            proof.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    steps = [record["effective_step"] for record in records]
    evidence["same_execution_step"] = len(steps) != len(set(steps))
    proof.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    assert len(requests) == len(attempts) == len(records) == 2, "two independent receipts required"
    assert all(
        result.request_id == identity and result.io_settled and result.state == "SUCCEEDED"
        for identity, result in zip(requests, outcomes, strict=True)
    )
    event_path = evidence_dir / "ctrl07-audit.jsonl"
    event_path.touch(exist_ok=False)
    asyncio.run(_audit_window(config, audit_anchor, set(owners), event_path))
    audit = [
        e
        for e in _observer_rows(event_path)
        if e["event_type"] in {"ACCEPTED", "EXECUTING", "COMPLETED"}
    ]
    evidence["fifo_commands"] = _fifo_order(records, audit)
    proof.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    assert all(command.io_settled for command in applied_commands)

    assert not evidence["timeouts"], "incomplete DCEMS responses, see execution evidence"
    assert all(r is not None and str(r.get("code")) == "200" for r in responses)
    while True:
        samples = _truth(
            {**config["generator"], "device_id": route[0], "point_id": route[1]},
            running_generation,
            issued_at,
            with_sequence=True,
            execution=True,
        )
        if set(steps) <= {r["sequence"] for r in samples}:
            break
        assert time.monotonic() < end, "missing DG execution steps"
        time.sleep(0.2)
    physical = _physical_writes(records, audit, case["commands"], samples)
    final = physical[-1]
    assert final["command_id"] == evidence["fifo_commands"][-1]
    low, high = bands[final["watts"]]
    evidence["original_bounds_w"] = [case["expected_lower"], case["expected_upper"]]
    evidence["final_command_id"] = final["command_id"]
    evidence["effective_bounds_w"] = [low, high]
    evidence["physical_writes"] = physical
    evidence["window_anchor"] = issued_at.isoformat()
    evidence["execution_windows"] = execution_windows(samples, issued_at)
    proof.write_text(json.dumps(evidence, default=str, indent=2), encoding="utf-8")
    feedback = _wait_feedback(
        dcems,
        {**case, "expected_lower": low, "expected_upper": high},
        final["time"],
        end,
        evidence_dir / "ctrl07-feedback.json",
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
            for item, command in zip(record["commands"], result.commands, strict=True):
                if not command.HasField("dispatched_at"):
                    item["dg_query"] = "NO_DISPATCH_EVIDENCE"
                    continue
                try:
                    item["device_event_id"] = _device_event(config["gateway_g2"], command)
                    execution = generator.GetInputExecution(
                        dg.GetInputExecutionRequest(
                            generation_id=generation, request_id=item["device_event_id"]
                        ),
                        metadata=_metadata(_inject_env(source)),
                        timeout=2,
                    )
                    assert execution.request_id == item["device_event_id"]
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
    assert (
        type(case.get("vendor_register")) is int and 0 <= case["vendor_register"] <= 65535
    ), "BLOCKED: missing scoped FC16 register"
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
        except HTTPError as exc:
            if exc.code not in {502, 503, 504}:
                raise
            response = {"code": f"HTTP_{exc.code}"}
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
    trace = evidence_dir / "stamp.jsonl"
    observed_rows = _observer_rows(trace) if trace.exists() else []
    sent = _paused_writes(observed_rows, case, issued_at, resume_requested_at)
    target_frames = [
        {k: row[k] for k in ("time", "function", "register", "words")}
        for row in observed_rows
        if row["time"] >= issued_at.timestamp()
        and row["function"] == 16
        and row["register"] == case["vendor_register"]
    ]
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
                "vendor_writes_during_pause": sent,
                "target_frames": target_frames,
                "vendor_writes_after_resume": _paused_writes(
                    observed_rows, case, resume_requested_at, datetime.now(UTC)
                ),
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
    assert retained, "BLOCKED: incomplete G1 history after outage"
    assert _route(config, case["point"]) == route, "G1 route changed during outage"
    assert sent > 0, "BLOCKED: no matching vendor write while paused"
    generator = {**config["generator"], "device_id": route[0], "point_id": route[1]}
    steps = sorted(
        (row["sequence"], row["time"], row["value"])
        for row in _truth(
            generator, running_generation, issued_at, with_sequence=True, execution=True
        )
    )
    (evidence_dir / "ctrl08-steps.json").write_text(
        json.dumps(steps, default=str), encoding="utf-8"
    )
    assert not requests, f"post-outage write on the tested G1 target: {requests}"
    _unchanged_target(steps, issued_at, recovered_at)
    if response is not None:
        assert (
            type(response.get("code")) in (int, str) and str(response["code"]).strip()
        ), "missing DCEMS response code"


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
            "-v",
            "ON_ERROR_STOP=1",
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
                "unique_nonempty_license_row": True,
                "vendor_server_authenticated": True,
                "vendor_db_container": dcems["db_container"],
                "vendor_server_container": dcems["server_container"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
