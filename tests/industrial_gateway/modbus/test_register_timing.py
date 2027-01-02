"""G2 变量版本与独立寄存器读取取证。"""

import pytest
from pymodbus.constants import ExcCodes

from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer

pytestmark = pytest.mark.module


@pytest.mark.asyncio
async def test_complete_independent_input_block():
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
    assert block == [0] * 4
    b = await store.update("b", 2.0)
    for _ in range(2):
        assert await server._handle_access(4, 0, 0, 4, block, None) is None
    assert a.updated_at is not None and b.updated_at is not None
    assert a.version == b.version == 1
    await store.update("a", 1.0)
    assert await server._handle_access(4, 0, 0, 4, block, None) is None
    assert store.read("a").version == 2


async def test_publish_versions_include_unread_values_but_not_rejected_items():
    store = VariableStore({"a": "float32", "b": "float32"}, revision="b" * 64)
    for version in (1, 2, 3):
        results = await store.update_many([("a", 1.0), ("b", "bad")])
        assert [r.success for r in results] == [True, False]
        assert store.read("a").version == version
        assert store.read("b").version == 0
