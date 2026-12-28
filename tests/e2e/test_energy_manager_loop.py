"""单机 AGC 实链，限定 D12 隔离栈和独占控制窗口。"""

from __future__ import annotations

import json
import math
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import data_generator_pb2 as generator
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em
from contracts import energy_manager_pb2_grpc as em_rpc
from tests.e2e.test_dcems_control import (
    _await_applied,
    _command_evidence,
    _device_event,
    _inject_env,
    _input_metadata,
    _query_settled,
    running_generation,
)
from tests.e2e.test_three_exit import _metadata, _redis, _redis_payload, _timestamp

__all__ = ["running_generation"]
pytestmark = [pytest.mark.e2e, pytest.mark.functional, pytest.mark.real_service, pytest.mark.docker]


def _target_lifetime(dto: cfg.EnergyManagerRuntimeConfig) -> timedelta:
    (mode,) = [m for m in dto.control_modes if m.enabled and m.mode == em.CONTROL_MODE_AGC]
    assert mode.target_source == cfg.ENERGY_TARGET_SOURCE_GRPC
    assert math.isfinite(mode.input_validity_s) and mode.input_validity_s > 0
    return timedelta(seconds=min(9.0, mode.input_validity_s))


def _power(spec: dict[str, Any], since: datetime) -> dict[str, Any]:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        for row in _redis(spec):
            if row["time"] < since:
                continue
            assert (
                row["data_level"] == "business"
                and row["business_point_id"] == spec["business_point_id"]
            )
            factor = {"watt": 0.001, "kilowatt": 1.0, "megawatt": 1000.0}
            row["value"] *= factor[row["unit"]]
            assert math.isfinite(row["value"])
            return row
        time.sleep(0.1)
    raise AssertionError("no fresh valid active power feedback from Sink")


def _switch_remote(
    dto: cfg.EnergyManagerRuntimeConfig,
    source: dict[str, Any],
    power: dict[str, Any],
    generation: str,
) -> dict[str, Any]:
    """仅通过 DG 授权输入切换仿真机组，分别读取切换前后的 Sink 业务样本。"""
    device = source["device_id"]
    (binding,) = [
        p for p in dto.point_bindings if p.device_id == device and p.point_role == "local_state_rep"
    ]
    assert (
        binding.business_point_id == "device_remote_control_enabled" and binding.data_type == "bool"
    )
    key = binding.redis_key
    point = {
        "url_env": power["url_env"],
        "device_id": device,
        "key": key,
        "point_id": key.rsplit(":", 1)[-1],
    }

    def observe(expected: bool) -> str:
        since = datetime.now(UTC)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            row = _redis_payload(point)
            if row and _timestamp(row["sample_time"]) >= since:
                assert row["wind_farm_id"] == dto.farm_id
                assert row["business_point_id"] == binding.business_point_id
                assert row["unit"] == binding.unit and row["data_level"] == "business"
                assert row["quality"] in ("GOOD", "good", 1, "1")
                assert type(row["value"]) is bool
                if row["value"] is expected:
                    return str(row["sample_id"])
            time.sleep(0.1)
        raise AssertionError(f"missing fresh remote-control status {expected}")

    local_id = observe(False)
    request_id = str(uuid4())
    env = _inject_env(source)
    with grpc.insecure_channel(source["endpoint"]) as channel:
        api = dg_rpc.DataGeneratorServiceStub(channel)
        reply = api.UpdateVariables(
            generator.UpdateVariablesRequest(
                generation_id=generation,
                device_id=device,
                request_id=request_id,
                values=[
                    generator.VariableUpdate(
                        point_id="remote_control_enabled", value=common.ScalarValue(sint64_value=1)
                    )
                ],
            ),
            metadata=_input_metadata(env, 10),
            timeout=10,
        )
        assert reply.accepted and reply.request_id == request_id
        applied = _await_applied(api, generation, request_id, env)
    remote_id = observe(True)
    assert remote_id != local_id
    return {
        "local_sample": local_id,
        "remote_sample": remote_id,
        "step": applied.effective_step,
        "request_id": request_id,
    }


def test_energy_manager_agc_reaches_generator_and_returns(
    live_e2e: dict[str, Any], running_generation: str, evidence_dir: Path
) -> None:
    """对齐实际分配、请求、执行、物理输入和新的有功反馈。"""
    config = live_e2e
    spec = config["services"]["energy-manager"]
    source = config["generator"]
    power = spec["power"]
    device = source["device_id"]
    assert spec["exclusive_simulation"] is True
    assert power["device_id"] == device and power["unit"] == "kW"
    assert power["business_point_id"].strip()
    assert power["key"].endswith(":" + power["point_id"])
    target = float(spec["target_kw"])
    assert math.isfinite(target) and 0 < target <= 2000
    assert all(
        item["endpoint"].startswith(("127.0.0.1:", "localhost:"))
        for item in (spec, source, config["commander"])
    )
    auth = _metadata(spec["control_token_env"])
    query = _metadata(spec["query_token_env"])
    if auth == query:
        pytest.fail("separate EM control and query identities required")
    with grpc.insecure_channel(spec["endpoint"]) as channel:
        api = em_rpc.EnergyManagerServiceStub(channel)
        service = common_rpc.CommonServiceStub(channel)
        live = service.GetConfig(common.Empty(), metadata=query, timeout=5)
        assert live.config_hash == config["configuration"]["expected_config_hash"]
        dto = cfg.EnergyManagerRuntimeConfig()
        assert live.applied_config.Unpack(dto) and dto.farm_id == spec["farm_id"]
        lifetime = _target_lifetime(dto)
        (measured,) = [
            point
            for point in dto.point_bindings
            if point.device_id == device and point.point_role == "p_meas"
        ]
        assert measured.redis_key == power["key"]
        assert measured.business_point_id == power["business_point_id"]
        remote = _switch_remote(dto, source, power, running_generation)
        before = _power(power, datetime.now(UTC))
        assert not math.isclose(before["value"], target), "target must exercise a physical step"
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            status = service.GetServiceStatus(common.Empty(), metadata=query, timeout=5)
            if status.runtime_state == common.RUNTIME_READY:
                break
            time.sleep(0.5)
        else:
            pytest.fail("EnergyManager did not become ready with real inputs")
        with pytest.raises(grpc.RpcError) as denied:
            api.SetControlEnabled(
                em.SetControlEnabledRequest(
                    request_id=str(uuid4()), scope=em.CONTROL_SCOPE_SERVICE, enabled=True
                ),
                metadata=query,
                timeout=5,
            )
        assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
        request = common.WatchRequest(topic="energy_manager.control_execution")
        request.filter.Pack(
            em.ControlExecutionWatchFilter(farm_id=spec["farm_id"], device_ids=[device])
        )
        view = common.WatchRequest(topic="energy_manager.device_control")
        view.filter.Pack(
            em.DeviceControlWatchFilter(
                scope=em.SUBSCRIPTION_SCOPE_FARM,
                include_inputs=True,
                include_output=True,
                include_intermediate=True,
            )
        )
        updates = service.Watch(request, metadata=query, timeout=40)
        states = service.Watch(view, metadata=query, timeout=40)

        def enable(scope: em.ControlScope.ValueType, enabled: bool, **fields: Any) -> None:
            change = em.SetControlEnabledRequest(
                request_id=str(uuid4()), scope=scope, enabled=enabled, **fields
            )
            response = api.SetControlEnabled(change, metadata=auth, timeout=5)
            assert response.accepted and response.request_id == change.request_id
            assert response.effective_enabled == enabled

        try:
            for stream in (updates, states):
                assert dict(stream.initial_metadata())["watch-ready"] == "1"
            enable(em.CONTROL_SCOPE_SERVICE, True)
            enable(em.CONTROL_SCOPE_MODE, True, control_mode=em.CONTROL_MODE_AGC)
            enable(em.CONTROL_SCOPE_DEVICE, True, device_id=device, channel=em.CONTROL_CHANNEL_P)
            issued = datetime.now(UTC)
            order = em.SetControlTargetRequest(
                request_id=str(uuid4()),
                control_mode=em.CONTROL_MODE_AGC,
                target=em.ControlTarget(p_agc_kw=target),
            )
            order.target_timestamp.FromDatetime(issued - timedelta(seconds=2))
            order.expires_at.FromDatetime(issued - timedelta(seconds=1))
            with pytest.raises(grpc.RpcError) as expired:
                api.SetControlTarget(order, metadata=auth, timeout=5)
            assert expired.value.code() == grpc.StatusCode.INVALID_ARGUMENT
            order.request_id = str(uuid4())
            issued = datetime.now(UTC)
            order.target_timestamp.FromDatetime(issued)
            order.expires_at.FromDatetime(issued + lifetime)
            ack = api.SetControlTarget(order, metadata=auth, timeout=5)
            assert ack.accepted and ack.target_valid and ack.request_id == order.request_id
            assert ack.accepted_target == order.target
            assert api.SetControlTarget(order, metadata=auth, timeout=5) == ack
            receipt = em.CommandExecutionUpdate()
            for frame in updates:
                assert frame.data.Unpack(receipt)
                if (
                    frame.emitted_at.ToDatetime(tzinfo=UTC) >= issued
                    and receipt.progress == em.COMMAND_PROGRESS_ACCEPTED
                ):
                    break
            else:
                pytest.fail("no accepted EM command")
            assert receipt.dispatch_config_hash == live.config_hash and receipt.request_id
            (entry,) = receipt.items
            assert (
                entry.device_id == device
                and entry.command_id
                and entry.channel == em.CONTROL_CHANNEL_P
            )
            calculated = None
            for frame in states:
                observation = em.EnergyControlObservation()
                assert frame.data.Unpack(observation)
                if observation.HasField("calculation"):
                    calc = observation.calculation
                    inputs = {item.name: item.sample for item in calc.inputs}
                    if (
                        calc.valid
                        and calc.calculated_at.ToDatetime(tzinfo=UTC) >= issued
                        and calc.channel == em.CONTROL_CHANNEL_P
                    ):
                        assert calc.config_hash == live.config_hash
                        assert inputs["selected_target"].value.double_value == target
                        assert inputs["p_meas"].valid and inputs["p_meas"].unit == "kW"
                        assert calc.HasField("p_ctrl_kw")
                        calculated = calc.p_ctrl_kw
                elif observation.allocation.cycle_id == receipt.cycle_id:
                    allocation = observation.allocation
                    assert calculated is not None and allocation.requested_total == calculated
                    assert allocation.config_hash == live.config_hash
                    (setting,) = allocation.allocations
                    assert setting.device_id == device and setting.HasField("p_set_kw")
                    break
            else:
                pytest.fail("no matching allocation cycle")
            settled = _query_settled(
                config["commander"]["endpoint"],
                receipt.request_id,
                spec["commander_query_token_env"],
            )
            details = _command_evidence(settled)
            (evidence_dir / "em-commander.json").write_text(
                json.dumps(details, indent=2), encoding="utf-8"
            )
            assert settled.io_settled and settled.state == "SUCCEEDED", details
            (item,) = settled.commands
            assert item.io_settled and item.outcome == "CONFIRMED_SUCCESS"
            assert item.device_id == device and item.command_id == entry.command_id
            assert item.point_id == spec["command_point_id"]
            with grpc.insecure_channel(source["endpoint"]) as dg:
                applied = _await_applied(
                    dg_rpc.DataGeneratorServiceStub(dg),
                    running_generation,
                    _device_event(config["gateway_g2"], item),
                    _inject_env(source),
                )
            after = _power(power, datetime.now(UTC))
            assert after["sample_id"] != before["sample_id"]
            (evidence_dir / "em-agc.json").write_text(
                json.dumps(
                    {
                        "generation_id": running_generation,
                        "config_hash": live.config_hash,
                        "cycle_id": receipt.cycle_id,
                        "request_id": receipt.request_id,
                        "command_id": item.command_id,
                        "device_event_id": applied.request_id,
                        "step": applied.effective_step,
                        "device_id": device,
                        "remote_control": remote,
                        "target_kw": target,
                        "allocated_kw": setting.p_set_kw,
                        "before": before,
                        "after": after,
                        "observed_error_kw": after["value"] - target,
                    },
                    default=str,
                    indent=2,
                ),
                encoding="utf-8",
            )
        finally:
            updates.cancel()
            states.cancel()
            enable(em.CONTROL_SCOPE_SERVICE, False)
