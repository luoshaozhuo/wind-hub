"""Commander 只读许可和独立业务反馈使用隔离 Redis 逻辑库。"""

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from commander.domain.command import (
    AcceptedCommand,
    CommandOutcome,
    CommandResult,
    CommandSpec,
    CommandState,
)
from commander.infrastructure.adapters.outbound.operations import load_operations
from commander.infrastructure.runtime_config import CommanderPlan, CommanderPoint, CommanderRoute
from contracts import configuration_pb2 as pb
from core.configuration.semantic_identity import point_table_identity
from core.infrastructure.redis_reader import _command
from core.infrastructure.runtime_config import CurrentRuntimeConfig, RuntimeBootstrap

pytestmark = [
    pytest.mark.module,
    pytest.mark.redis,
    pytest.mark.real_service,
    pytest.mark.functional,
]


async def test_operation_evidence(redis_service: str, monkeypatch: pytest.MonkeyPatch) -> None:
    host, port = redis_service.rsplit(":", 1)
    prefix = uuid4().hex
    output = CommanderPoint("cmd", "start", "bool", "bool", "1", "1", ())
    route = CommanderRoute(
        "task", "wt", "gw", "gateway:1234", "localhost:8888", "ads", True, (output,)
    )
    plan = CommanderPlan("cmdr", "farm", "v1", "localhost:9999", (), (route,))
    data = pb.ServiceRuntimeConfigResponse(service_id="cmdr")

    def policy(kind: str, ident: str) -> pb.DomainPolicy:
        return data.policies.add(
            kind=kind, id=ident, farm_id="farm", enabled=True, object_id="wt", revision=1
        )

    policy("binding", "b").binding_spec.CopyFrom(
        pb.BindingSpec(consumer="cmdr", resource_id="r", access="read")
    )
    policy("resource", "r").resource_spec.CopyFrom(
        pb.ResourceSpec(
            kind="redis", sink_id="redis", delivery_id="del", db_index=4, key_prefix=prefix
        )
    )
    policy("operation", "on").operation_spec.CopyFrom(
        pb.OperationSpec(
            action="start",
            value=1,
            output_role="start",
            feedback_role="running",
            command_task_id="task",
            permit_role="remote",
            interlock_id="ready",
            timeout_ms=60000,
        )
    )
    sink = pb.ServiceRuntimeConfigResponse(service_id="svc")
    sink.sink.farm.farm_id = "farm"
    target = sink.sink.targets.add(
        id="redis", target_type="redis", hostname=host, port=int(port), enabled=True
    )
    target.target_parameters.add(column="key_prefix").value.string_value = prefix
    target.target_parameters.add(column="db_index").value.sint64_value = 4
    sink.sink.deliveries.add(
        id="del",
        sink_id="redis",
        sink_service_id="svc",
        collector_id="c",
        data_level="business",
        delivery_mode="realtime",
        effective_enabled=True,
        device_group="g",
        point_group="g",
    )
    sink.sink.devices.add(
        device_id="wt",
        farm_id="farm",
        group="g",
        point_table_name="t",
        protocol="ads",
        enabled=True,
    )
    table = sink.sink.point_tables.add(table_name="t", protocol="ads")
    for name in ("start", "ready", "remote", "running"):
        policy("signal", name).signal_spec.CopyFrom(
            pb.SignalSpec(
                role=name,
                device_id="wt",
                point=name,
                unit="1",
                approved_digest="a" * 64,
                reviewed_ms=1,
                reviewer_id="reviewer",
                max_skew_ms=5000,
            )
        )
        table.points.add(
            point_name="cmd" if name == "start" else name,
            business_point_name=name,
            business_unit="1",
            point_groups=["g"],
        )

    async def fetch(boot, kind):
        assert boot.service_id == "svc" and kind == pb.SERVICE_SINK
        return CurrentRuntimeConfig("v1", sink)

    monkeypatch.setattr(
        "commander.infrastructure.adapters.outbound.operations.get_runtime_config", fetch
    )
    guard = await load_operations(
        RuntimeBootstrap("cmdr", "localhost:1"), CurrentRuntimeConfig("v1", data), plan, ("svc",)
    )
    now = datetime.now(UTC)
    command = CommandSpec("wt", "cmd", True, "v1", now + timedelta(seconds=30), "on")
    reader, writer = await asyncio.open_connection(host, int(port))

    async def publish(name: str, **changes) -> None:
        payload = {
            "sample_id": "id",
            "wind_farm_id": "farm",
            "device_id": "wt",
            "point_id": name,
            "collector_id": "c",
            "point_table_id": point_table_identity(table),
            "business_point_id": name,
            "unit": "1",
            "data_level": "business",
            "quality": "good",
            "sample_time": datetime.now(UTC).isoformat(),
            "value": True,
        }
        payload.update(changes)
        writer.write(_command("SET", f"{prefix}:farm:c:wt:{name}", json.dumps(payload), "EX", "60"))
        await writer.drain()
        assert await reader.readline() == b"+OK\r\n"

    try:
        writer.write(_command("SELECT", "4"))
        await writer.drain()
        assert await reader.readline() == b"+OK\r\n"
        await publish("ready")
        with pytest.raises(PermissionError):
            await guard.check(command, "web_operator")
        await publish("remote")
        await guard.check(command, "web_operator")
        original = AcceptedCommand("id", "r", "web_operator", command, now, 1)
        result = CommandResult(
            original,
            CommandState.SUCCEEDED,
            CommandOutcome.CONFIRMED_SUCCESS,
            None,
            None,
            now,
            now,
            now,
        )
        await publish("running", sample_time=now.isoformat())
        assert await guard.observe(result) is None
        await publish("running", value=False)
        pending = await guard.observe(result)
        assert pending and pending.state == "PENDING" and pending.value is False
        await publish("running")
        confirmed = await guard.observe(result)
        assert confirmed and confirmed.state == "CONFIRMED" and confirmed.at and confirmed.at > now
        late = await guard.observe(
            replace(
                result,
                dispatched_at=now - timedelta(minutes=2),
                completed_at=now - timedelta(seconds=1),
            )
        )
        assert late and late.state == "TIMEOUT" and late.value is None
        for bad in (
            replace(command, value=False),
            replace(command, point_id="remote"),
            replace(command, config_reference="old"),
            replace(command, expires_at=now),
        ):
            with pytest.raises(PermissionError):
                await guard.check(bad, "web_operator")
        for change in (
            {"quality": "bad"},
            {"sample_time": (now - timedelta(seconds=10)).isoformat()},
            {"point_table_id": "old"},
            {"value": False},
            {"value": 1},
            {"data_level": "raw"},
        ):
            await publish("ready", **change)
            with pytest.raises(PermissionError):
                await guard.check(command, "web_operator")
    finally:
        writer.close()
        await writer.wait_closed()
