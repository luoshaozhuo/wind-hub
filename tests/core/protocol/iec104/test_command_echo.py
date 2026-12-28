"""用本地 IEC104 从站验证终止应答与原线路命令严格关联。"""

import pytest
from hat.drivers import iec104, net

from core.application.protocol_contract import ProtocolWrite, WriteOutcome
from core.domain import ConnectionEndpoint, PointAccess
from core.infrastructure.protocol.iec104 import IEC104Driver
from tests.core.protocol.conftest import make_point, make_table
from tests.support.process import free_port

pytestmark = pytest.mark.module


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "value", "other"),
    [
        ("C_SE_NC_1", 500.0, 500.000030517578125),
        ("C_SE_NA_1", 0.0, 1 / 32767),
        ("C_SE_NC_1", 0.1, None),
        ("C_SE_NA_1", 0.5, None),
    ],
)
async def test_distinct_wire_echo_cannot_confirm(kind, value, other):
    addr = net.TcpAddress("127.0.0.1", free_port())
    seen = []

    async def serve(conn):
        (msg,) = await conn.receive()
        seen.append(msg)
        reply = msg._replace(cause=iec104.CommandResCause.ACTIVATION_CONFIRMATION)
        await conn.send([reply])
        end = msg._replace(cause=iec104.CommandResCause.ACTIVATION_TERMINATION)
        if other is not None:
            end = end._replace(command=msg.command._replace(value=type(msg.command.value)(other)))
        await conn.send([end])
        await conn.wait_closed()

    server = await iec104.listen(serve, addr)
    point = make_point(
        "p",
        access=PointAccess.WRITE,
        ca=1,
        ioa=2001,
        type_id=kind,
        command_mode="direct",
        confirmation="act_term",
    )
    driver = IEC104Driver(
        ConnectionEndpoint("127.0.0.1", addr.port), make_table("iec104", point), {}
    )
    try:
        await driver.connect()
        result = await driver.write_one(ProtocolWrite("p", value))
        assert len(seen) == 1
        assert result.outcome is (
            WriteOutcome.CONFIRMED_SUCCESS if other is None else WriteOutcome.UNKNOWN
        )
        assert result.termination_confirmed == (other is None)
    finally:
        await driver.close()
        await server.async_close()
