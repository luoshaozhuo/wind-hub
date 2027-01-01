"""Commander 只读许可和独立业务反馈使用隔离 Redis 逻辑库。"""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest

from commander.domain.command import (
    CommandSpec,
)
from commander.infrastructure.adapters.outbound.operations import load_operations
from commander.infrastructure.runtime_config import CommanderPlan, CommanderPoint, CommanderRoute
from contracts import configuration_pb2 as pb
from contracts.ordered_values import micros
from contracts.redis_frame import Cell, Columns, Definition, Frame, Layout, install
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
    route = CommanderRoute("task", "wt", "ads", True, (output,))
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
        device_type="turbine",
        model_id="model",
        ip="127.0.0.1",
        port=851,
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
            point_groups=["g", "acquisition"] if name in ("ready", "remote") else ["g"],
            dtype="bool",
            raw_dtype="bool",
            protocol="ads",
            scale=1,
            raw_unit="1",
            raw_quantity="state",
            business_quantity="state",
            raw_unit_symbol="1",
            business_unit_symbol="1",
            raw_scale_to_base=1,
            business_scale_to_base=1,
        )

    data.redis_layouts.add(
        delivery_id="del",
        farm_id="farm",
        collector_id="c",
        collector_task_id="test",
        point_group="g",
        data_level="business",
        devices=sink.sink.devices,
        point_table=table,
        source_point_group="acquisition",
        sink_id="redis",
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

    fields = Columns(("ready", "remote"), (0, 1), (None, None), (None, None))
    trusted = Definition(
        "test", "farm", "c", "test", "wt", point_table_identity(table), "protocol", fields, "??"
    )
    install((trusted,))
    cells: dict[str, Cell] = {}

    async def publish(name: str, **changes) -> None:
        payload: dict[str, Any] = {
            "sample_id": "id",
            "wind_farm_id": "farm",
            "device_id": "wt",
            "point_id": name,
            "collector_id": "c",
            "point_table_id": point_table_identity(table),
            "business_point_id": name,
            "unit": "1",
            "data_level": "protocol",
            "quality": "good",
            "sample_time": datetime.now(UTC).isoformat(),
            "value": True,
        }
        payload.update(changes)
        at = micros(datetime.fromisoformat(str(payload["sample_time"])))
        expiry = at // 1000 + 60000
        cells[name] = Cell(
            name,
            0 if name == "ready" else 1,
            None,
            None,
            payload["value"],
            payload["quality"],
            None,
            at,
            at,
            expiry,
            at,
            expiry,
        )
        frame = Frame(
            "test",
            "farm",
            "c",
            "test",
            "wt",
            payload["point_table_id"],
            payload["data_level"],
            tuple(cells.values()),
        )
        # 用不受信的生产者构造非法身份和数据类型，不能修改接收方定义。
        foreign = Definition(
            "test",
            "farm",
            "c",
            "test",
            "wt",
            frame.table,
            frame.level,
            fields,
            "Q?" if type(payload["value"]) is int else "??",
        )
        raw = Layout(foreign).encode(frame)
        key = frame.key(prefix).encode()
        writer.write(
            b"*3\r\n$3\r\nSET\r\n$%d\r\n" % len(key)
            + key
            + b"\r\n$%d\r\n" % len(raw)
            + raw
            + b"\r\n"
        )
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
