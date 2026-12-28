"""使用现有协议 Server 的真实 ADS/AMS TCP 互操作验收。"""

from __future__ import annotations

import pytest

from core.application.protocol_contract import ProtocolWrite, WriteOutcome
from core.application.settings import ADSLocalConfig
from core.domain import ConnectionEndpoint, PointAccess
from core.domain.value_objects import DataType
from core.infrastructure.protocol.ads import ADSDriver
from tests.core.protocol.conftest import make_point, make_table
from tests.fixtures.servers.ads_virtual import EndpointPlan, _ADSVirtualServer
import asyncio
from tests.core.protocol.conftest import modbus_driver, iec104_driver, modbus_server, iec104_server


async def exercise(reader, writer, name, command, value):
    await reader.connect()
    try:
        assert (await reader.read_one(name)).point_id == name
        await writer.connect()
        try:
            sample, reply = await asyncio.gather(
                reader.read_one(name), writer.write_one(ProtocolWrite(command, value))
            )
            assert sample.point_id == name
            assert reply.outcome is WriteOutcome.CONFIRMED_SUCCESS
        finally:
            await writer.close()
    finally:
        await reader.close()
    await writer.connect()
    try:
        assert (
            await writer.write_one(ProtocolWrite(command, value))
        ).outcome is WriteOutcome.CONFIRMED_SUCCESS
    finally:
        await writer.close()


@pytest.mark.asyncio
async def test_direct_modbus(modbus_server):
    await exercise(
        modbus_driver(modbus_server.port),
        modbus_driver(modbus_server.port),
        "speed",
        "command",
        25.5,
    )


@pytest.mark.asyncio
async def test_direct_iec104(iec104_server):
    await exercise(
        iec104_driver(iec104_server.port),
        iec104_driver(iec104_server.port),
        "power",
        "switch",
        True,
    )


@pytest.mark.asyncio
async def test_direct_ads():
    point = make_point(
        "power", access=PointAccess.READ_WRITE, symbol="MAIN.power", data_type="REAL"
    )
    plan = EndpointPlan(
        device_id="ads-adapter-test",
        protocol="ads",
        host="127.0.0.37",
        port=48898,
        options={},
        points=(point,),
        data_types={"power": DataType.FLOAT32},
    )
    server = _ADSVirtualServer(plan)

    def create():
        return ADSDriver(
            ConnectionEndpoint(plan.host, 851),
            make_table("ads", point),
            {"target_net_id": "127.0.0.37.1.1"},
        )

    await server.start()
    try:
        await ADSDriver.initialize_local(ADSLocalConfig("127.0.0.1.1.1", "127.0.0.1"))
        try:
            await exercise(create(), create(), "power", "power", 15.0)
        finally:
            await ADSDriver.close_local()
    finally:
        await server.stop()
