"""用本地 IEC104 从站验证终止应答与原线路命令严格关联。"""

import asyncio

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
    "fault",
    [
        "no_con",
        "no_term",
        "negative",
        "wrong_origin",
        "wrong_ioa",
        "wrong_ca",
        "wrong_select",
        "late",
        "test_flag",
    ],
)
async def test_terminal_phase(fault):
    value = 123.0
    kind = "C_SE_NC_1"
    addr = net.TcpAddress("127.0.0.1", free_port())
    seen = []

    async def serve(conn):
        (msg,) = await conn.receive()
        seen.append(msg)
        reply = msg._replace(cause=iec104.CommandResCause.ACTIVATION_CONFIRMATION)
        if fault == "negative":
            reply = reply._replace(is_negative_confirm=True)
        if fault != "no_con":
            await conn.send([reply])
        end = msg._replace(cause=iec104.CommandResCause.ACTIVATION_TERMINATION)
        if fault == "wrong_origin":
            end = end._replace(originator_address=1)
        if fault == "wrong_ioa":
            end = end._replace(io_address=2002)
        if fault == "wrong_ca":
            end = end._replace(asdu_address=2)
        if fault == "wrong_select":
            end = end._replace(command=msg.command._replace(select=True))
        if fault == "test_flag":
            end = end._replace(is_test=True)
        if fault == "late":
            await asyncio.sleep(3.15)
            if not conn.is_open:
                return
        if fault not in ("negative", "no_term"):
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
            WriteOutcome.CONFIRMED_FAILURE if fault == "negative" else WriteOutcome.UNKNOWN
        )
        assert not result.termination_confirmed
        if fault == "late":
            await asyncio.sleep(0.25)
            assert not driver.is_open()
    finally:
        await driver.close()
        await server.async_close()
