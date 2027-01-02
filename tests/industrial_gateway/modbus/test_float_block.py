"""连续只读寄存器保留逐点校验和数据时效边界。"""

import struct
from datetime import UTC, datetime, timedelta

import pytest

from contracts.scalar_codec import decode_scalar, encode_scalar
from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer
from tests.industrial_gateway.protocol_helpers import WriteCapture, free_port

pytestmark = [pytest.mark.module, pytest.mark.functional]


def test_float_block_reads_current_slots() -> None:
    store = VariableStore({"a": "float32", "b": "float32"})
    server = DeviceModbusServer(
        host="127.0.0.1",
        port=free_port(),
        unit_id=1,
        mappings=tuple(
            RegisterMapping("dev", name, "holding", 10 + 2 * i, "float32")
            for i, name in enumerate(("a", "b"))
        ),
        store=store,
        on_write=WriteCapture(),
        allowed_writes=frozenset(),
    )
    read = server._read_registers
    assert read(1, 3, 10, 4) is None
    store.publish_batch([("a", 1.25), ("b", -4.0)])
    assert read(1, 3, 10, 4) == struct.pack(">ff", 1.25, -4.0)
    for args in [
        (2, 3, 10, 4),
        (1, 4, 10, 4),
        (1, 3, 11, 2),
        (1, 3, 10, 1),
        (1, 3, 12, 4),
        (1, 3, 10, 126),
    ]:
        assert read(*args) is None
    results = store.publish_batch([("a", 2.5), ("b", 1e80), ("missing", 1.0)])
    assert [r.success for r in results] == [True, False, False]
    assert read(1, 3, 10, 4) == struct.pack(">ff", 2.5, -4.0)
    stamp = datetime.now(UTC) + timedelta(seconds=1)
    assert store.accept_source("a", 5.0, stamp, stamp + timedelta(seconds=1), stamp)
    assert read(1, 3, 10, 4) is None
    server.required_sources = frozenset({"b"})
    assert read(1, 3, 12, 2) is None


def test_scalar_oneof_preserves_types() -> None:
    for value in (None, 0.0, -1.5, True, 0, "x", b"x"):
        decoded = decode_scalar(encode_scalar(value))
        assert type(decoded) is type(value) and decoded == value
    invalid = encode_scalar(0.0)
    invalid.double_value = float("nan")
    with pytest.raises(ValueError):
        decode_scalar(invalid)
