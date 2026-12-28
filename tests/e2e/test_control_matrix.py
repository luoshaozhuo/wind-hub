"""D10 control scenarios: actual OEM issuance, physical DG execution and OEM feedback.

Every configured phase is a separate real DCEMS request or model disturbance.
Only explicitly signed GRID measurement cases may report MEASURED without qualification.
"""

from __future__ import annotations

import json
import math
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.test_control_safety import _unchanged_target
from tests.e2e.test_dcems_control import (
    _api,
    _await_applied,
    _command_evidence,
    _events,
    _inject_env,
    _input_metadata,
    _login,
    _new_requests,
    _request_id,
    _route,
    _settled,
    _verify_route,
    running_generation,
)
from tests.e2e.test_three_exit import _dcems, _sql, _truth
from tests.support.standard_cases import control, record_case, verify_inputs

# running_generation 是跨模块 pytest fixture：导入即在本模块注册，供参数注入。
__all__ = ["running_generation"]

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

CONTROL_CASES = (
    "CTRL-01",
    "CTRL-02",
    "CTRL-03",
    "CTRL-04",
    "CTRL-05",
    "CTRL-06",
)

REQUIRED_PHASE_KINDS = {
    "CTRL-01": {"p_positive", "p_zero", "q_negative", "limit"},
    "CTRL-02": {"start_stop", "mode_change", "rate_limit", "inertia_setting"},
    "CTRL-03": {"nominal_agc", "unreachable_target", "disabled_unit"},
    "CTRL-04": {"q_positive", "q_negative", "voltage_mode"},
    "CTRL-05": {
        "deadband",
        "low_frequency",
        "high_frequency",
        "boundary",
        "recovery",
    },
    "CTRL-06": {"rising_rocof", "falling_rocof", "threshold", "recovery"},
}


def _disturbance(
    stub: dg_rpc.DataGeneratorServiceStub,
    generation_id: str,
    inputs: list[dict[str, Any]],
    token_env: str,
) -> list[str]:
    receipts: list[str] = []
    for item in inputs:
        request_id = str(uuid4())
        accepted = stub.UpdateVariables(
            dg.UpdateVariablesRequest(
                generation_id=generation_id,
                device_id=item["device_id"],
                request_id=request_id,
                values=[
                    dg.VariableUpdate(
                        point_id=item["point_id"],
                        value=(
                            common.ScalarValue(sint64_value=item["value"])
                            if isinstance(item["value"], int)
                            else common.ScalarValue(double_value=float(item["value"]))
                        ),
                    )
                ],
            ),
            metadata=_input_metadata(token_env, 10),
            timeout=10,
        )
        assert accepted.accepted and accepted.request_id == request_id, accepted
        _await_applied(stub, generation_id, request_id, token_env)
        receipts.append(request_id)
    return receipts


def _grid_proof(
    generator: dict[str, Any],
    generation_id: str,
    issued_at: datetime,
    case: dict[str, Any],
    phase: dict[str, Any],
) -> dict[str, Any]:
    """用同一物理步的频率与变化率证明扰动，不能用注入请求值充当实测。"""
    (update,) = phase["input_updates"]
    assert update["point_id"] in {"grid_frequency_input", "sim_grid_frequency_input"}
    grid = {**generator, "device_id": update["device_id"]}
    target = float(update["value"])
    nominal = float(case["nominal_hz"])
    frequency_case = case["id"] == "CTRL-05"
    limit = float(case["deadband_hz" if frequency_case else "threshold_hz_s"])
    assert 0 < limit < math.inf and 0 < nominal < math.inf and 0 < target < math.inf
    kind = phase["phase_kind"]
    deadline = time.monotonic() + float(phase["feedback_timeout_s"])
    while time.monotonic() < deadline:
        rates = {
            (r["sequence"], r["time"]): r["value"]
            for r in _truth(
                {**grid, "point_id": "frequency_rocof"},
                generation_id,
                issued_at,
                execution=True,
                with_sequence=True,
            )
            if r["time"] >= issued_at
        }
        for row in _truth(
            {**grid, "point_id": "grid_frequency_2"},
            generation_id,
            issued_at,
            execution=True,
            with_sequence=True,
        ):
            hz, stamp = row["value"], row["time"]
            key = (row["sequence"], stamp)
            if key not in rates or not math.isclose(hz, target, abs_tol=1e-5):
                continue
            rate = rates[key]
            delta = hz - nominal
            if {
                "deadband": abs(delta) < limit,
                "low_frequency": delta < -limit,
                "high_frequency": delta > limit,
                "boundary": math.isclose(abs(delta), limit, abs_tol=1e-5),
                "rising_rocof": rate > limit,
                "falling_rocof": rate < -limit,
                "threshold": math.isclose(abs(rate), limit, abs_tol=1e-5),
                "recovery": abs(delta) < 1e-5 and abs(rate) < 1e-5,
            }[kind]:
                return {
                    "device": grid["device_id"],
                    "time": stamp.isoformat(),
                    "hz": hz,
                    "rocof_hz_s": rate,
                }
        time.sleep(0.5)
    raise AssertionError(f"No measured GRID response for {kind}")


def _response_channels(case_id: str, phase: dict[str, Any]) -> list[dict[str, Any]]:
    """方向比较使用指定响应点，其他点仍逐项核验。"""
    rows: list[dict[str, Any]] = phase["measurements"]
    if case_id != "CTRL-01" or (len(rows) == 1 and "response_point_id" not in phase):
        return rows
    point = phase.get("response_point_id")
    matches = [
        m
        for m in rows
        if m["source_point_id"] == point and m["dcems_device_id"] == phase["dcems_device_id"]
    ]
    assert point and len(matches) == 1, "BLOCKED: ambiguous P/Q response_point_id"
    return [matches[0], *(m for m in rows if m is not matches[0])]


def _require_farm_entry(phase: dict[str, Any]) -> None:
    members = {m["dcems_device_id"] for m in phase["measurements"]}
    entry = phase.get("dcems_device_id")
    assert (
        entry and entry not in members
    ), "BLOCKED: single turbine command cannot prove farm dispatch"


def _feedback(
    case: dict[str, Any],
    phase: dict[str, Any],
    issued_at: datetime,
    dcems: dict[str, Any],
    *,
    before_command: bool = False,
    observations_path: Path | None = None,
) -> dict[str, Any]:
    observations = _response_channels(case["id"], phase)
    assert isinstance(observations, list) and observations
    deadline = time.monotonic() + float(phase["feedback_timeout_s"])
    windows: list[dict[datetime, dict[str, Any]]] = [{} for _ in observations]
    last: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        last = []
        matched = True
        for measurement, by_time in zip(observations, windows, strict=True):
            sql = _sql(measurement["sql"])
            query = {
                **dcems,
                "sql": sql,
                "device_id": measurement["dcems_device_id"],
                "measurement_point_id": measurement["dcems_point_id"],
                "source_device_id": measurement["source_device_id"],
                "source_point_id": measurement["source_point_id"],
            }
            for row in _dcems(query):
                stamp = row["time"]
                if stamp < issued_at:
                    continue
                prior = by_time.setdefault(stamp, row)
                assert prior["value"] == row["value"], "conflicting feedback"
            rows = [by_time[stamp] for stamp in sorted(by_time)]
            required = int(measurement["min_samples"])
            assert required >= 3
            rows = rows[-required:]
            if len(rows) < required or (
                not before_command
                and any(
                    not float(measurement["lower"]) <= row["value"] <= float(measurement["upper"])
                    for row in rows
                )
            ):
                matched = False
                last.append(
                    {
                        "device_id": measurement["dcems_device_id"],
                        "point_id": measurement["dcems_point_id"],
                        "count": len(rows),
                        "required": required,
                        "bounds": [measurement["lower"], measurement["upper"]],
                        "observed": [(row["time"].isoformat(), row["value"]) for row in rows],
                    }
                )
            else:
                last.append(
                    {
                        "device_id": measurement["dcems_device_id"],
                        "point_id": measurement["dcems_point_id"],
                        "count": len(rows),
                        "observed": [(row["time"].isoformat(), row["value"]) for row in rows],
                        "first_time": rows[0]["time"].isoformat(),
                        "last_time": rows[-1]["time"].isoformat(),
                        "first_value": rows[0]["value"],
                        "last_value": rows[-1]["value"],
                    }
                )
        if observations_path is not None:
            observations_path.write_text(
                json.dumps({"since": issued_at.isoformat(), "measurements": last}, indent=2),
                encoding="utf-8",
            )
        if matched:
            return {"measurements": last}
        time.sleep(1)
    raise AssertionError(
        f"{case['id']}: actual DCEMS feedback did not satisfy the complete "
        f"device/point/time/quality/value acceptance vector: {last}"
    )


def _range_watch(case_id: str, phase: dict[str, Any]) -> float:
    """拒绝试验只适用于已核实的 DCEMS 单机有功上限。"""
    assert case_id == "CTRL-01" and phase["phase_kind"] == "limit"
    assert phase["source"] == "dcems_web" and phase["control_point"] == "ctrlActPow"
    assert phase["control_value"] == 4500
    duration = float(phase["rejection_watch_s"])
    assert 30 <= duration < math.inf
    return duration


def _verify_range_rejection(response: dict[str, Any]) -> None:
    assert str(response.get("code")) == "400", "expected Vendor business rejection"
    assert response.get("msg") == "有功设定值超出范围: 0-2000.0", "unrelated Vendor error"


def _response_limit(phase: dict[str, Any]) -> float:
    """只使用本阶段已批准的判据，阈值未签发时不得发令。"""
    fields = {
        "UP": "minimum_delta",
        "DOWN": "minimum_delta",
        "LIMITED": "maximum_delta",
        "RECOVER": "maximum_recovery_error",
    }
    direction = phase.get("expected_direction")
    assert direction in fields, "BLOCKED: unapproved response direction"
    key = fields[direction]
    value = phase.get(key)
    assert (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
        and (value > 0 if key == "minimum_delta" else value >= 0)
    ), f"BLOCKED: missing or invalid {key}"
    return float(value)


def _validate_phases(case: dict[str, Any]) -> None:
    """发令前一次校验所有阶段，避免执行半套清单后才发现缺项。"""
    case_id = case["id"]
    phases = case["phases"]
    assert isinstance(phases, list)
    missing = REQUIRED_PHASE_KINDS[case_id] - {phase["phase_kind"] for phase in phases}
    assert not missing, f"BLOCKED: {case_id} missing phases {sorted(missing)}"
    for phase in phases:
        assert (
            phase["control_point"].casefold() != "ctrlreactpow"
            or phase["control_point"] == "ctrlReActPow"
        ), "BLOCKED: actual DCEMS point is ctrlReActPow"
    if case_id in {"CTRL-05", "CTRL-06"}:
        assert phases[-1]["phase_kind"] == "recovery"
        for phase in phases:
            (update,) = phase["input_updates"]
            assert update["point_id"] in {"grid_frequency_input", "sim_grid_frequency_input"}
            assert math.isfinite(float(update["value"])) and float(update["value"]) > 0
        assert all(phase["source"] == "dg_disturbance" for phase in phases)
    if case_id in {"CTRL-03", "CTRL-04"}:
        participants = None
        for phase in phases:
            assert phase["source"] == "dcems_web"
            measurements = phase["measurements"]
            assert len(measurements) >= 10
            for field in ("dcems_device_id", "source_device_id"):
                identities = {item[field] for item in measurements}
                assert all(identities) and len(identities) == len(measurements), (
                    "AGC/AVC requires one measurement per independent device",
                    field,
                )
            pairs = {(item["dcems_device_id"], item["source_device_id"]) for item in measurements}
            if participants is None:
                participants = pairs
            assert pairs == participants, "farm membership changed between phases"
        assert all("total_bounds" in phase for phase in phases)


def _measure_grid(
    case: dict[str, Any], config: dict[str, Any], generation: str, path: Path
) -> None:
    """仅测量真实 GRID 扰动及独立功率反馈，不授予控制资格。"""
    assert case["id"] in {"CTRL-05", "CTRL-06"}
    generator = config["generator"]
    phases: list[dict[str, Any]] = []
    assert case["phases"]
    with grpc.insecure_channel(generator["endpoint"]) as channel:
        rpc = dg_rpc.DataGeneratorServiceStub(channel)
        for phase in case["phases"]:
            start = datetime.now(UTC)
            ids = _disturbance(rpc, generation, phase["input_updates"], _inject_env(generator))
            grid = _grid_proof(generator, generation, start, case, phase)
            samples = _feedback(
                case,
                phase,
                max(start, datetime.fromisoformat(grid["time"])),
                config["dcems"],
                before_command=True,
            )
            phases.append(
                {
                    "phase": phase["phase_kind"],
                    "issued_at": start.isoformat(),
                    "stimulus_request_ids": ids,
                    "grid": grid,
                    "feedback": samples,
                }
            )
            path.write_text(
                json.dumps(
                    {
                        "case": case["id"],
                        "generation": generation,
                        "status": "MEASURED"
                        if len(phases) == len(case["phases"])
                        else "INCOMPLETE",
                        "qualified": False,
                        "phases": phases,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )


@pytest.mark.parametrize("case_id", CONTROL_CASES)
def test_oem_control_physical_response_and_recovery_matrix(
    live_e2e: dict[str, Any],
    evidence_dir: Path,
    running_generation: str,
    case_id: str,
    request: pytest.FixtureRequest,
) -> None:
    cases = live_e2e["control_cases"]
    assert (
        isinstance(cases, dict) and case_id in cases
    ), f"BLOCKED: missing approved {case_id} control acceptance scenario"
    case = cases[case_id]
    if case_id != "CTRL-01" and case.get("qualification_mode", "FORMAL") != "MEASURED":
        case = control(case_id, case)
    record_case(evidence_dir / f"{case_id}.sha256", case)
    assert case["id"] == case_id
    phases = case["phases"]
    _validate_phases(case)
    dcems = live_e2e["dcems"]
    for role in ("generator", "gateway_g2", "commander"):
        docker_inspect(live_e2e[role]["container"], live_e2e["business_project"])
    docker_inspect(dcems["db_container"], dcems["compose_project"])
    mode = case.get("qualification_mode", "FORMAL")
    assert mode in {"FORMAL", "MEASURED"}
    if mode == "MEASURED":
        assert case_id in {"CTRL-05", "CTRL-06"}
        request.node.user_properties.append(("control_qualification", "MEASURED"))
        _measure_grid(case, live_e2e, running_generation, evidence_dir / f"{case_id}-measured.json")
        return
    for phase in phases:
        for observation in _response_channels(case_id, phase):
            _sql(observation["sql"])
        if case_id in {"CTRL-03", "CTRL-04"}:
            _require_farm_entry(phase)
    session = _login(dcems)
    # Frozen design: the OEM control write enters on Gateway1 (plant control);
    # Gateway2 only appears later as the execution-side delivery to DG.
    ingress = live_e2e["gateway_g1"]
    generator = live_e2e["generator"]
    evidence: list[dict[str, Any]] = []
    routes: dict[str, tuple[str, str]] = {}
    missing: dict[str, str] = {}
    for point in dict.fromkeys(phase["control_point"] for phase in phases):
        try:
            routes[point] = _route(live_e2e, point)
        except AssertionError as exc:
            if not str(exc).startswith("BLOCKED:"):
                raise
            missing[point] = str(exc)
    (evidence_dir / f"{case_id}-routes.json").write_text(
        json.dumps({"routes": routes, "blocked": missing}, indent=2), encoding="utf-8"
    )
    assert not missing, f"BLOCKED: {missing}"
    assert phases[0]["expected_direction"] == "BASELINE"
    limits = {}
    for index, phase in enumerate(phases):
        if phase["expected_direction"] == "REJECT_RANGE":
            _range_watch(case_id, phase)
            assert index > 0 and phase["dcems_device_id"] == phases[0]["dcems_device_id"]
            assert phase["control_point"] == phases[0]["control_point"]
        elif index:
            limits[index] = _response_limit(phase)
    baselines: dict[tuple[tuple[str, str, str, str], ...], float] = {}

    prior_values = baselines.copy()
    with grpc.insecure_channel(generator["endpoint"]) as channel:
        dg_stub = dg_rpc.DataGeneratorServiceStub(channel)
        if case_id in {"CTRL-05", "CTRL-06"}:
            verify_inputs(
                dg_stub,
                running_generation,
                [u for phase in phases for u in phase["input_updates"]],
                (("authorization", f"Bearer {require_token(generator['token_env'])}"),),
            )
        for phase_index, phase in enumerate(phases):
            # 首次切换物理量时，先从同一组实际测点建立基线，禁止用有功基线计算无功变化。
            channels = tuple(
                (
                    m["dcems_device_id"],
                    m["dcems_point_id"],
                    m["source_device_id"],
                    m["source_point_id"],
                )
                for m in _response_channels(case_id, phase)
            )
            if case_id == "CTRL-01":
                channels = channels[:1]
            if phase_index and channels not in baselines:
                samples = _feedback(case, phase, datetime.now(UTC), dcems, before_command=True)[
                    "measurements"
                ]
                baselines[channels] = (
                    sum(m["last_value"] for m in samples)
                    if case_id in {"CTRL-03", "CTRL-04"}
                    else samples[0]["last_value"]
                )
            method = phase["source"]
            assert method in {"dcems_web", "dg_disturbance"}
            route = _route(live_e2e, phase["control_point"])
            assert routes[phase["control_point"]] == route, "G1 route changed during control matrix"
            previous = {event.event_id for event in _events(ingress, "protocol write event")}
            rejecting = phase["expected_direction"] == "REJECT_RANGE"
            if rejecting:
                assert previous, "BLOCKED: missing G1 history anchor"
            issued_at = datetime.now(UTC)
            disturbance_ids: list[str] = []
            grid_proof = None
            if method == "dcems_web":
                assert phase["control_point"] and math.isfinite(float(phase["control_value"]))
                response = _api(
                    os.environ[dcems["url_env"]],
                    "/api/config/setParam",
                    token=session,
                    body={
                        "param": {
                            f"{phase['dcems_device_id']}_{phase['control_point']}": float(
                                phase["control_value"]
                            )
                        }
                    },
                )
                if rejecting:
                    _verify_range_rejection(response)
                    watch = _range_watch(case_id, phase)
                    # 多留一次录制刷新时间，必须取到覆盖整个观察期的物理步。
                    time.sleep(watch + 1)
                    after = _events(ingress, "protocol write event")
                    retained = bool(previous.intersection(e.event_id for e in after))
                    requests = _new_requests(
                        after, ingress["gateway_id"], phase["control_point"], previous, issued_at
                    )
                    rows = _truth(
                        {**generator, "device_id": route[0], "point_id": route[1]},
                        running_generation,
                        issued_at,
                        with_sequence=True,
                        execution=True,
                    )
                    steps = sorted((row["sequence"], row["time"], row["value"]) for row in rows)
                    rejection = {
                        "phase": phase_index,
                        "phase_kind": "limit",
                        "issued_at": issued_at.isoformat(),
                        "generation": running_generation,
                        "route": route,
                        "value_kw": phase["control_value"],
                        "code": response["code"],
                        "message": response["msg"],
                        "history_retained": retained,
                        "target_requests": requests,
                        "steps": steps,
                        "downstream_limiting": "NOT_RUN",
                    }
                    (evidence_dir / "CTRL-01-rejection.json").write_text(
                        json.dumps(rejection, default=str), encoding="utf-8"
                    )
                    assert not requests, "rejected command reached G1"
                    assert retained, "BLOCKED: incomplete G1 history"
                    _unchanged_target(steps, issued_at, issued_at + timedelta(seconds=watch))
                    evidence.append({**rejection, "steps": len(steps)})
                    continue
                assert response.get("code") == "200", response
            else:
                assert phase["input_updates"]
                disturbance_ids = _disturbance(
                    dg_stub,
                    running_generation,
                    phase["input_updates"],
                    _inject_env(generator),
                )

                if case_id in {"CTRL-05", "CTRL-06"}:
                    grid_proof = _grid_proof(generator, running_generation, issued_at, case, phase)
                    (evidence_dir / f"{case_id}-{phase_index}-grid.json").write_text(
                        json.dumps(grid_proof, indent=2), encoding="utf-8"
                    )
            request_id = _request_id(
                previous, ingress, issued_at=issued_at, point=phase["control_point"]
            )
            result = _settled(live_e2e["commander"], request_id, ingress=ingress)
            _verify_route(result, route)
            assert result.request_id == request_id
            assert result.io_settled and result.state == "SUCCEEDED", _command_evidence(result)
            assert result.commands, result
            for item in result.commands:
                assert item.state == "SUCCEEDED"
                assert item.outcome == "CONFIRMED_SUCCESS" and item.io_settled
                assert item.command_id
                # The Commander ID is propagated to physical model execution.
                applied = _await_applied(
                    dg_stub,
                    running_generation,
                    item.command_id,
                    _inject_env(generator),
                )
                assert applied.state == "APPLIED" and applied.effective_step > 0

            (evidence_dir / f"{case_id}-{phase_index}-execution.json").write_text(
                json.dumps(
                    {
                        "generation": running_generation,
                        "issued_at": issued_at.isoformat(),
                        "route": route,
                        "receipt": _command_evidence(result),
                        "effective_step": applied.effective_step,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            try:
                measurement = _feedback(
                    case,
                    phase,
                    issued_at,
                    dcems,
                    observations_path=evidence_dir / f"{case_id}-{phase_index}-feedback.json",
                )
            except AssertionError:
                # 保留真实设定和输出轨迹，区分模型响应与 Vendor 回读差异。
                points = {route} | {
                    (m["source_device_id"], m["source_point_id"]) for m in phase["measurements"]
                }
                traces = []
                for device, point in sorted(points):
                    actual = _truth(
                        {**generator, "device_id": device, "point_id": point},
                        running_generation,
                        issued_at,
                    )
                    traces.append(
                        {
                            "device": device,
                            "point": point,
                            "samples": [(r["time"].isoformat(), r["value"]) for r in actual],
                        }
                    )
                (evidence_dir / f"{case_id}-{phase_index}-dg.json").write_text(
                    json.dumps(traces), encoding="utf-8"
                )
                raise
            if case_id in {"CTRL-03", "CTRL-04"}:
                total = sum(item["last_value"] for item in measurement["measurements"])
                lower, upper = phase["total_bounds"]
                assert float(lower) <= total <= float(upper), (
                    case_id,
                    phase_index,
                    total,
                    lower,
                    upper,
                )
                measurement["farm_total"] = total
            observed_value = float(
                measurement.get(
                    "farm_total",
                    measurement["measurements"][0]["last_value"],
                )
            )
            reference = observed_value
            if phase_index == 0:
                baselines[channels] = observed_value
                assert phase["expected_direction"] == "BASELINE"
            else:
                direction = phase["expected_direction"]
                limit = limits[phase_index]
                # 连续升降以同一测量通道的前次有效响应为准，恢复仍回到原始基线。
                reference = baselines[channels]
                if case_id == "CTRL-01" and direction in {"UP", "DOWN"}:
                    reference = prior_values.get(channels, reference)
                delta = observed_value - reference
                if direction == "UP":
                    assert delta >= limit, (case_id, phase_index, delta)
                elif direction == "DOWN":
                    assert delta <= -limit, (case_id, phase_index, delta)
                else:
                    assert direction in {"LIMITED", "RECOVER"}
                    assert abs(delta) <= limit, (case_id, phase_index, delta)
            prior_values[channels] = observed_value
            evidence.append(
                {
                    "phase": phase_index,
                    "phase_kind": phase["phase_kind"],
                    "observed_value": observed_value,
                    "baseline_value": baselines[channels],
                    "direction_reference": reference,
                    "method": method,
                    "issued_at": issued_at.isoformat(),
                    "control_entry_gateway": "gateway_g1",
                    "execution_gateway": "gateway_g2",
                    "gateway_request_id": request_id,
                    "commander_ids": [i.command_id for i in result.commands],
                    "stimulus_request_ids": disturbance_ids,
                    "grid": grid_proof,
                    "feedback": measurement,
                }
            )

    (evidence_dir / f"{case_id.lower()}-real-control.json").write_text(
        json.dumps(
            {
                "scenario": case_id,
                "source": "actual DCEMS server or a DG frequency disturbance",
                "generation_id": running_generation,
                "phases": evidence,
                "web_ack_as_execution_proof": False,
                "protocol_ack_as_execution_proof": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
