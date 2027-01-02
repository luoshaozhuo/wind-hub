"""Real hat-drivers IEC104 client against DeviceIEC104Server over loopback TCP.

Covers connection, GI/read quality semantics, spontaneous reporting, direct and
select-before-execute control confirmation, type boundaries, authorization,
ACK≠APPLIED contract, reconnect and resource release.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import pytest
from hat.drivers import iec104, net
from hat.drivers.iec101 import common as iec101

import industrial_gateway.infrastructure.adapters.inbound.iec104.server as iec104_server
from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.iec104.server import DeviceIEC104Server
from tests.industrial_gateway.protocol_helpers import StubVariable, WriteCapture, free_port
from tests.support.gateway_writes import write_ids

pytestmark = pytest.mark.module

_CA = 1


def _variables() -> dict[str, StubVariable]:
    return {
        "sp": StubVariable("bool", {"ca": _CA, "ioa": 100, "type": "M_SP_NA_1"}),
        "meas": StubVariable("float32", {"ca": _CA, "ioa": 101, "type": "M_ME_NC_1"}),
        "cmd_direct": StubVariable("bool", {"ca": _CA, "ioa": 200, "type": "C_SC_NA_1"}),
        "cmd_select": StubVariable(
            "int16", {"ca": _CA, "ioa": 201, "type": "C_SE_NB_1", "command_mode": "select_execute"}
        ),
        "cmd_denied": StubVariable("bool", {"ca": _CA, "ioa": 202, "type": "C_SC_NA_1"}),
    }


class _Env:
    def __init__(self) -> None:
        self.port = free_port()
        self.capture = WriteCapture()
        self.store = VariableStore(
            {
                "sp": "bool",
                "meas": "float32",
                "cmd_direct": "bool",
                "cmd_select": "int16",
                "cmd_denied": "bool",
            }
        )
        self.server = DeviceIEC104Server(
            host="127.0.0.1",
            port=self.port,
            variables=_variables(),
            store=self.store,
            on_write=self.capture,
            allowed_writes=frozenset({"cmd_direct", "cmd_select"}),
        )

    async def start(self) -> None:
        await self.server.start()

    async def stop(self) -> None:
        await self.server.stop()

    async def connect(self) -> iec104.Connection:
        return await iec104.connect(net.TcpAddress("127.0.0.1", self.port), response_timeout=10)


@pytest.fixture
async def env() -> AsyncIterator[_Env]:
    instance = _Env()
    await instance.start()
    try:
        yield instance
    finally:
        await instance.stop()


def _gi() -> iec101.InterrogationMsg:
    return iec101.InterrogationMsg(
        is_test=False,
        originator_address=0,
        asdu_address=_CA,
        request=20,
        is_negative_confirm=False,
        cause=iec101.CommandReqCause.ACTIVATION,
    )


def _single(ioa: int, on: bool, *, select: bool) -> iec104.CommandMsg:
    # 104 连接层使用带 time 字段的 CommandMsg（hat.drivers.iec104.common）。
    return iec104.CommandMsg(
        is_test=False,
        originator_address=0,
        asdu_address=_CA,
        io_address=ioa,
        command=iec101.SingleCommand(
            iec101.SingleValue.ON if on else iec101.SingleValue.OFF, select, 0
        ),
        is_negative_confirm=False,
        time=None,
        cause=iec101.CommandReqCause.ACTIVATION,
    )


async def _receive_matching(conn: iec104.Connection, predicate: Any) -> Any:
    """Collect messages (spontaneous reports may interleave) until predicate holds."""
    while True:
        batch = await asyncio.wait_for(conn.receive(), timeout=10)
        for message in batch:
            if predicate(message):
                return message


async def _gi_messages(conn: iec104.Connection) -> list[object]:
    await conn.send([_gi()])
    collected: list[object] = []
    while True:
        batch = await asyncio.wait_for(conn.receive(), timeout=10)
        collected.extend(batch)
        done = [
            item
            for item in collected
            if isinstance(item, iec101.InterrogationMsg)
            and (
                item.cause is iec101.CommandResCause.ACTIVATION_TERMINATION
                or item.is_negative_confirm
            )
        ]
        if done:
            return collected


@pytest.mark.asyncio
async def test_gi_reports_quality_until_genuine_value(env: _Env) -> None:
    conn = await env.connect()
    try:
        messages = await _gi_messages(conn)
        interrogations = [item for item in messages if isinstance(item, iec101.InterrogationMsg)]
        assert interrogations[0].is_negative_confirm is False
        assert interrogations[-1].cause is iec101.CommandResCause.ACTIVATION_TERMINATION
        data_msgs = [item for item in messages if isinstance(item, iec101.DataMsg)]
        by_ioa = {
            msg.io_address: msg
            for msg in data_msgs
            if msg.cause is iec101.DataResCause.INTERROGATED_STATION
        }
        assert set(by_ioa) == {100, 101}
        assert by_ioa[100].data.quality.invalid is True
        assert by_ioa[101].data.quality.invalid is True

        await env.store.update("sp", True)
        await env.store.update("meas", 7.5)
        messages = await _gi_messages(conn)
        by_ioa = {
            msg.io_address: msg
            for msg in messages
            if isinstance(msg, iec101.DataMsg)
            and msg.cause is iec101.DataResCause.INTERROGATED_STATION
        }
        assert by_ioa[100].data.value is iec101.SingleValue.ON
        assert by_ioa[100].data.quality.invalid is False
        assert by_ioa[101].data.value.value == pytest.approx(7.5)
    finally:
        await conn.async_close()


@pytest.mark.asyncio
async def test_read_single_point_and_unknown_ca_negative(env: _Env) -> None:
    await env.store.update("meas", 1.25)
    conn = await env.connect()
    try:
        await conn.send(
            [
                iec101.ReadMsg(
                    is_test=False,
                    originator_address=0,
                    asdu_address=_CA,
                    io_address=101,
                    cause=iec101.CommandReqCause.ACTIVATION,
                )
            ]
        )
        message = await _receive_matching(
            conn,
            lambda item: isinstance(item, iec101.DataMsg)
            and item.cause is iec101.DataResCause.REQUEST,
        )
        assert message.data.value.value == pytest.approx(1.25)

        await conn.send([_gi()._replace(asdu_address=99)])
        answer = await _receive_matching(
            conn,
            lambda item: isinstance(item, iec101.InterrogationMsg) and item.is_negative_confirm,
        )
        assert answer.is_negative_confirm is True
    finally:
        await conn.async_close()


@pytest.mark.asyncio
async def test_spontaneous_reporting_on_store_change(env: _Env) -> None:
    conn = await env.connect()
    try:
        await env.store.update("sp", True)
        deadline = asyncio.get_running_loop().time() + 5
        seen = None
        while asyncio.get_running_loop().time() < deadline:
            batch = await asyncio.wait_for(conn.receive(), timeout=10)
            for message in batch:
                if isinstance(message, iec101.DataMsg) and message.io_address == 100:
                    seen = message
            if seen is not None:
                break
        assert seen is not None
        assert seen.cause is iec101.DataResCause.SPONTANEOUS
        assert seen.data.value is iec101.SingleValue.ON
    finally:
        await conn.async_close()


@pytest.mark.asyncio
async def test_direct_command_ack_is_capture_not_physical_completion(env: _Env) -> None:
    conn = await env.connect()
    try:
        await conn.send([_single(200, True, select=False)])
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert isinstance(answer, iec104.CommandMsg)
        assert answer.is_negative_confirm is False
        assert answer.cause is iec101.CommandResCause.ACTIVATION_CONFIRMATION
        # 协议确认仅代表受理/模型写入；禁止伪造物理完成（ACT_TERM）。
        assert env.store.read("cmd_direct").value is True
        assert env.capture.events == [("cmd_direct", True)]
        further = await asyncio.wait_for(conn.receive(), timeout=0.5)
        for message in further:
            assert not (
                isinstance(message, iec104.CommandMsg)
                and message.cause is iec101.CommandResCause.ACTIVATION_TERMINATION
            )
    except TimeoutError:
        pass  # 无后续消息即为期望行为
    finally:
        await conn.async_close()


@pytest.mark.asyncio
async def test_command_rejections_are_negative_and_silent(env: _Env) -> None:
    conn = await env.connect()
    try:
        # 未授权点位：负确认，模型不变，不捕获。
        await conn.send([_single(202, True, select=False)])
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is True
        assert env.store.read("cmd_denied").value is None
        assert env.capture.events == []

        # 未知 IOA：负确认。
        await conn.send([_single(999, True, select=False)])
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is True

        # 类型边界：ASDU 命令类型与点位配置不符（SingleCommand → C_SE_NB_1）→ 负确认。
        await conn.send([_single(201, True, select=False)])
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is True
        assert env.store.read("cmd_select").value is None
        assert env.capture.events == []
    finally:
        await conn.async_close()


@pytest.mark.asyncio
async def test_select_before_execute_lifetime_and_stale_rejection(
    env: _Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = {"now": 100.0}
    monkeypatch.setattr(iec104_server, "monotonic", lambda: clock["now"])
    conn = await env.connect()
    try:
        select_msg = iec104.CommandMsg(
            is_test=False,
            originator_address=0,
            asdu_address=_CA,
            io_address=201,
            command=iec101.ScaledCommand(iec101.ScaledValue(5), True),
            is_negative_confirm=False,
            time=None,
            cause=iec101.CommandReqCause.ACTIVATION,
        )
        await conn.send([select_msg])
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is False
        # SELECT 只登记选择，不写模型、不捕获控制。
        assert env.store.read("cmd_select").value is None
        assert env.capture.events == []

        # 执行值与选择值不一致：拒绝。
        await conn.send(
            [select_msg._replace(command=iec101.ScaledCommand(iec101.ScaledValue(6), False))]
        )
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is True

        # 重新选择并正确执行：受理。
        await conn.send([select_msg])
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is False
        await conn.send(
            [select_msg._replace(command=iec101.ScaledCommand(iec101.ScaledValue(5), False))]
        )
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is False
        assert env.store.read("cmd_select").value == 5
        assert env.capture.events == [("cmd_select", 5)]

        # 过期选择（超过 5 秒）必须拒绝后要求重新选择。
        await conn.send(
            [select_msg._replace(command=iec101.ScaledCommand(iec101.ScaledValue(5), True))]
        )
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is False
        clock["now"] += 6.0
        await conn.send(
            [select_msg._replace(command=iec101.ScaledCommand(iec101.ScaledValue(5), False))]
        )
        [answer] = await asyncio.wait_for(conn.receive(), timeout=10)
        assert answer.is_negative_confirm is True
    finally:
        await conn.async_close()


@pytest.mark.asyncio
async def test_concurrent_sessions_and_reconnect_release(env: _Env) -> None:
    first = await env.connect()
    second = await env.connect()
    try:
        await asyncio.gather(_gi_messages(first), _gi_messages(second))
    finally:
        await first.async_close()
        await second.async_close()

    for _ in range(3):
        again = await env.connect()
        try:
            await _gi_messages(again)
        finally:
            await again.async_close()

    assert env.server.is_serving
    await env.server.stop()
    assert not env.server.is_serving
    env.server = DeviceIEC104Server(
        host="127.0.0.1",
        port=env.port,
        variables=_variables(),
        store=env.store,
        on_write=env.capture,
        allowed_writes=frozenset({"cmd_direct", "cmd_select"}),
    )
    await env.server.start()
    final = await env.connect()
    try:
        await _gi_messages(final)
    finally:
        await final.async_close()
        await env.server.stop()


@pytest.mark.asyncio
async def test_out_of_range_value_degrades_without_killing_reporter() -> None:
    """归一化点位越界值必须降级 INVALID 质量，不得杀死自发上报任务。"""
    port = free_port()
    store = VariableStore({"norm": "float32"})
    server = DeviceIEC104Server(
        host="127.0.0.1",
        port=port,
        variables={"norm": StubVariable("float32", {"ca": _CA, "ioa": 300, "type": "M_ME_NA_1"})},
        store=store,
        on_write=WriteCapture(),
        allowed_writes=frozenset(),
    )
    await server.start()
    conn = await iec104.connect(net.TcpAddress("127.0.0.1", port), response_timeout=10)
    try:
        await store.update("norm", 5.0)  # 超出归一化 [-1,1)
        degraded = await _receive_matching(
            conn,
            lambda item: isinstance(item, iec101.DataMsg) and item.io_address == 300,
        )
        assert degraded.data.quality.invalid is True

        # 后续合法值仍能自发上报：证明上报任务未被越界值杀死。
        await store.update("norm", 0.25)
        recovered = await _receive_matching(
            conn,
            lambda item: isinstance(item, iec101.DataMsg)
            and item.io_address == 300
            and not item.data.quality.invalid,
        )
        # M_ME_NA_1 归一化量化步长 1/32767，容差取协议量化误差。
        assert recovered.data.value.value == pytest.approx(0.25, abs=1e-3)
    finally:
        await conn.async_close()
        await server.stop()


@pytest.mark.parametrize("applied", [False, True])
async def test_termination_requires_execution_proof(applied: bool) -> None:
    async def capture(point: str, value: Any):
        async def check() -> bool:
            return applied

        return check

    port = free_port()
    server = DeviceIEC104Server(
        host="127.0.0.1",
        port=port,
        variables={
            "cmd": StubVariable(
                "bool", {"ca": _CA, "ioa": 200, "type": "C_SC_NA_1", "confirmation": "act_term"}
            )
        },
        store=VariableStore({"cmd": "bool"}),
        on_write=capture,
        allowed_writes=frozenset({"cmd"}),
    )
    await server.start()
    try:
        conn = await iec104.connect(net.TcpAddress("127.0.0.1", port), response_timeout=10)
        try:
            await conn.send([_single(200, True, select=False)])
            messages = list(await asyncio.wait_for(conn.receive(), 2))
            assert messages[0].cause is iec101.CommandResCause.ACTIVATION_CONFIRMATION
            if applied:
                if len(messages) == 1:
                    messages.extend(await asyncio.wait_for(conn.receive(), 2))
                assert messages[1].cause is iec101.CommandResCause.ACTIVATION_TERMINATION
            else:
                assert len(messages) == 1
                with pytest.raises(TimeoutError):
                    await asyncio.wait_for(conn.receive(), 0.15)
        finally:
            await conn.async_close()
    finally:
        await server.stop()


@pytest.mark.parametrize("confirmation", ["act_con", "act_term", "default"])
@pytest.mark.parametrize("mode", ["direct", "select_execute"])
async def test_repeated_setpoints_over_real_gateway_socket(mode: str, confirmation: str) -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock

    from core.application.protocol_contract import ProtocolWrite, WriteOutcome
    from core.domain import ConnectionEndpoint, PointAccess
    from core.infrastructure.protocol.iec104 import IEC104Driver
    from industrial_gateway.application.runtime import GatewayApplicationRuntime
    from industrial_gateway.application.simulation import SimulationCommand, SimulationOutcome
    from industrial_gateway.infrastructure.runtime import _make_listener
    from tests.core.protocol.conftest import make_point, make_table

    port = free_port()
    mapping = SimpleNamespace(variable_id="p", target_point_id="p")
    control = SimpleNamespace(
        enabled=True,
        simulation=True,
        mappings=[mapping],
        target=SimpleNamespace(request_timeout_ms=3000),
    )
    settings = SimpleNamespace(
        read_stale_after_ms=1000,
        device_id="wt",
        desired_state="START",
        listen_host="127.0.0.1",
        listen_port=port,
        control=control,
    )
    variable = StubVariable(
        "float32",
        {
            "ca": 1,
            "ioa": 2001,
            "type": "C_SE_NC_1",
            "command_mode": mode,
            **({} if confirmation == "default" else {"confirmation": confirmation}),
        },
    )
    resolved = SimpleNamespace(protocol="iec104", variables={"p": variable}, settings=settings)
    config = SimpleNamespace(servers={"g": resolved}, revision="rev", service=Mock())
    runtime = GatewayApplicationRuntime(
        config, build_listener=_make_listener, build_forwarder=Mock(), observability=Mock()
    )
    instance = runtime.instances["g"]
    listener = instance.protocol_server
    assert listener is not None
    point = make_point(
        "p",
        access=PointAccess.WRITE,
        ca=1,
        ioa=2001,
        type_id="C_SE_NC_1",
        command_mode=mode,
        **({} if confirmation == "default" else {"confirmation": confirmation}),
    )
    driver = IEC104Driver(ConnectionEndpoint("127.0.0.1", port), make_table("iec104", point), {})
    instance.lifecycle.request_start()
    await listener.start()
    instance.lifecycle.mark_running()
    try:
        await driver.connect()
        for index, value in enumerate((500.0, 500.0, 510.0)):

            def receipt(cmd: SimulationCommand, state: str) -> SimulationOutcome:
                return SimulationOutcome(cmd.request_id, True, state, generation_id="gen")

            accept = AsyncMock(side_effect=lambda cmd: receipt(cmd, "ACCEPTED"))
            applied = AsyncMock(side_effect=lambda cmd: receipt(cmd, "APPLIED"))
            runtime.protocol_input = accept
            runtime.protocol_result = applied
            result = await driver.write_one(ProtocolWrite("p", value))
            assert result.outcome is WriteOutcome.CONFIRMED_SUCCESS
            assert result.termination_confirmed == (confirmation != "act_con")
            accept.assert_awaited_once()
            call = accept.await_args
            assert call is not None
            command = call.args[0]
            assert command.value == value and command.point_id == "p"
            assert command.request_id == write_ids(runtime)[index]
            assert applied.await_count == int(confirmation != "act_con")
        if mode == "select_execute":

            async def revoke() -> None:
                raise PermissionError("authorization revoked after SELECT")

            with pytest.raises(PermissionError):
                await driver.write_one(ProtocolWrite("p", 600.0, before_execute=revoke))
            assert len(write_ids(runtime)) == 3
            assert not driver.is_open()
    finally:
        await driver.close()
        await listener.stop()


@pytest.mark.asyncio
async def test_interrogation_respects_source_deadline(env: _Env) -> None:
    """总召逐点核验失源，旧帧重读不得恢复有效位。"""
    from datetime import UTC, datetime, timedelta

    conn = await env.connect()
    try:

        async def invalid() -> bool:
            messages = await _gi_messages(conn)
            (measurement,) = [
                msg
                for msg in messages
                if isinstance(msg, iec101.DataMsg)
                and msg.cause is iec101.DataResCause.INTERROGATED_STATION
                and msg.io_address == 101
            ]
            return bool(measurement.data.quality.invalid)

        stamp = datetime.now(UTC)
        expiry = stamp + timedelta(milliseconds=500)
        assert env.store.accept_source("meas", 7.5, stamp, expiry, stamp)
        assert not await invalid()
        await asyncio.sleep(0.51)
        now = datetime.now(UTC)
        assert not env.store.accept_source("meas", 7.5, stamp, expiry, now)
        assert await invalid()
        fresh = datetime.now(UTC)
        assert env.store.accept_source(
            "meas", 7.5, fresh, fresh + timedelta(milliseconds=500), fresh
        )
        assert not await invalid()
    finally:
        await conn.async_close()
