"""G2 变量版本与独立寄存器读取取证。"""

from unittest.mock import Mock

import pytest
from pymodbus.constants import ExcCodes

from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer

pytestmark = pytest.mark.module


@pytest.mark.asyncio
async def test_version_trace_only_after_complete_independent_input_block(monkeypatch):
    import industrial_gateway.infrastructure.adapters.inbound.modbus.server as modbus

    trace = Mock(mode="full")
    monkeypatch.setattr(modbus, "timing_sink", lambda role: trace)
    store = VariableStore({"a": "float32", "b": "float32"}, revision="a" * 64)
    server = DeviceModbusServer(
        host="127.0.0.1",
        port=0,
        unit_id=7,
        mappings=tuple(
            RegisterMapping("dev", k, "input", i * 2, "float32") for i, k in enumerate(("a", "b"))
        ),
        store=store,
        read_stale_after_ms=500,
    )
    block = [0] * 4
    a = await store.update("a", 1.0)
    assert await server._handle_access(4, 0, 0, 4, block, None) == ExcCodes.DEVICE_FAILURE
    trace.timing.assert_not_called()
    b = await store.update("b", 2.0)
    for _ in range(2):
        assert await server._handle_access(4, 0, 0, 4, block, None) is None
    trace.timing.assert_called_once()
    info = trace.timing.call_args.kwargs
    assert a.updated_at is not None and b.updated_at is not None
    assert info["detail"]["address_version_updated_at"] == [
        (0, 1, a.updated_at.isoformat()),
        (2, 1, b.updated_at.isoformat()),
    ]
    assert info["at"] == int(info["detail"]["first_encoded_ns"])
    await store.update("a", 1.0)
    assert await server._handle_access(4, 0, 0, 4, block, None) is None
    assert trace.timing.call_count == 2
    assert trace.timing.call_args.kwargs["detail"]["address_version_updated_at"][0][:2] == (0, 2)


@pytest.mark.asyncio
async def test_publish_versions_include_unread_values_but_not_rejected_items(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from contracts import industrial_gateway_pb2 as pb
    from contracts.scalar_codec import encode_scalar
    from industrial_gateway.infrastructure.adapters.inbound.grpc import data_server

    trace = Mock(mode="full")
    monkeypatch.setattr(data_server, "timing_sink", lambda role: trace)
    store = VariableStore({"a": "float32", "b": "float32"}, revision="b" * 64)
    registers = tuple(
        RegisterMapping("dev", k, "input", i * 2, "float32") for i, k in enumerate(("a", "b"))
    )
    config = SimpleNamespace(
        protocol="modbus",
        registers=registers,
        settings=SimpleNamespace(device_id="dev", control=SimpleNamespace(simulation=object())),
    )
    runtime = Mock()
    runtime.instances = {"g": SimpleNamespace(config=config, store=store)}
    key = "WIND_HUB_TEST_VERSION"
    monkeypatch.setenv(key, "a" * 32)
    runtime.config.service.security.callers = [
        SimpleNamespace(caller_id="dg", permissions=["inject"], token_env=key)
    ]
    context = Mock()
    context.invocation_metadata.return_value = (("authorization", "Bearer " + "a" * 32),)

    async def publish(gateway, values, lease, caller):
        assert (gateway, caller) == ("g", "dg")
        return await store.update_many(values)

    runtime.update_variables = AsyncMock(side_effect=publish)
    service = data_server.GatewayGrpcService(runtime)
    try:
        request = pb.UpdateVariablesRequest(
            gateway_id="g",
            values=[
                pb.VariableUpdate(variable_id="a", value=encode_scalar(1.0)),
                pb.VariableUpdate(variable_id="b", value=encode_scalar("bad")),
            ],
        )
        for version in (1, 2):
            result = await service.UpdateVariables(request, context)
            assert [x.success for x in result.results] == [True, False]
            rows = trace.timing.call_args.kwargs["detail"]["address_version_updated_at"]
            assert len(rows) == 1 and rows[0][:2] == (0, version)
        trace.mode = "basic"
        await service.UpdateVariables(request, context)
        assert trace.timing.call_count == 2
    finally:
        await service.close()
