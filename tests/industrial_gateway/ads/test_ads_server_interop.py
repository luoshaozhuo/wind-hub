"""Real pyads client against DeviceAdsServer over loopback AMS/TCP.

Covers connection, symbol/handle read-write, batched SumRead/SumWrite, device
notifications, type boundaries, illegal symbols, authorization, concurrency,
reconnect and resource release. The pyads Linux router connects to the standard
AMS/TCP port 48898, so the listener is bound to a dedicated loopback IP.
"""

from __future__ import annotations

import asyncio
import ctypes
import multiprocessing
import os
import threading
from multiprocessing.connection import Connection

import pyads
import pytest
from pyads import constants as ads_const

from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.ads.server import DeviceAdsServer
from tests.industrial_gateway.protocol_helpers import StubVariable, WriteCapture

pytestmark = pytest.mark.module


class _NoteHeader(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("hNotification", ctypes.c_uint32),
        ("nTimeStamp", ctypes.c_uint64),
        ("cbSampleSize", ctypes.c_uint32),
    ]


_HOST = "127.0.0.22"
_TCP_PORT = 48898
_NET_ID = "127.0.0.22.1.1"
_AMS_PORT = 851


def _variables() -> dict[str, StubVariable]:
    return {
        "setpoint": StubVariable("float32", {"symbol": "MAIN.setpoint"}),
        "counter": StubVariable("int32", {"symbol": "MAIN.counter"}),
        "flag": StubVariable("bool", {"symbol": "MAIN.flag"}),
        "readonly": StubVariable("float32", {"symbol": "MAIN.readonly"}),
    }


class _Env:
    def __init__(self) -> None:
        self.capture = WriteCapture()
        self.store = VariableStore(
            {"setpoint": "float32", "counter": "int32", "flag": "bool", "readonly": "float32"}
        )
        self.server = DeviceAdsServer(
            host=_HOST,
            port=_TCP_PORT,
            target_net_id=_NET_ID,
            ams_port=_AMS_PORT,
            variables=_variables(),
            store=self.store,
            on_write=self.capture,
            allowed_writes=frozenset({"setpoint", "counter", "flag"}),
        )

    async def start(self) -> None:
        await self.server.start()

    async def stop(self) -> None:
        await self.server.stop()

    def open(self) -> pyads.Connection:
        conn = pyads.Connection(_NET_ID, _AMS_PORT, ip_address=_HOST)
        conn.open()
        return conn


@pytest.fixture
async def env() -> _Env:
    instance = _Env()
    await instance.start()
    try:
        yield instance
    finally:
        await instance.stop()


@pytest.mark.asyncio
async def test_symbol_and_handle_read_write(env: _Env) -> None:
    await env.store.update("setpoint", 12.5)
    await env.store.update("counter", -7)
    await env.store.update("flag", True)

    def ops() -> None:
        conn = env.open()
        try:
            assert conn.read_by_name("MAIN.setpoint", pyads.PLCTYPE_REAL) == pytest.approx(12.5)
            assert conn.read_by_name("MAIN.counter", pyads.PLCTYPE_DINT) == -7
            assert conn.read_by_name("MAIN.flag", pyads.PLCTYPE_BOOL) is True

            conn.write_by_name("MAIN.setpoint", 3.75)
            conn.write_by_name("MAIN.counter", 42)
            conn.write_by_name("MAIN.flag", False)

            handle = conn.get_handle("MAIN.setpoint")
            try:
                value = conn.read(ads_const.ADSIGRP_SYM_VALBYHND, handle, pyads.PLCTYPE_REAL)
                assert value == pytest.approx(3.75)
                conn.write(ads_const.ADSIGRP_SYM_VALBYHND, handle, 1.5, pyads.PLCTYPE_REAL)
            finally:
                conn.release_handle(handle)
        finally:
            conn.close()

    await asyncio.to_thread(ops)
    assert env.store.read("setpoint").value == pytest.approx(1.5)
    assert env.store.read("counter").value == 42
    assert env.store.read("flag").value is False
    assert ("setpoint", 3.75) in env.capture.events
    assert ("counter", 42) in env.capture.events


@pytest.mark.asyncio
async def test_sum_read_and_sum_write(env: _Env) -> None:
    await env.store.update("setpoint", 2.5)
    await env.store.update("counter", 100)

    def ops() -> None:
        conn = env.open()
        try:
            values = conn.read_list_by_name(["MAIN.setpoint", "MAIN.counter"])
            assert values["MAIN.setpoint"] == pytest.approx(2.5)
            assert values["MAIN.counter"] == 100
            statuses = conn.write_list_by_name({"MAIN.setpoint": 9.5, "MAIN.counter": -3})
            assert all(status == "no error" for status in statuses.values())
        finally:
            conn.close()

    await asyncio.to_thread(ops)
    assert env.store.read("setpoint").value == pytest.approx(9.5)
    assert env.store.read("counter").value == -3
    assert ("setpoint", 9.5) in env.capture.events
    assert ("counter", -3) in env.capture.events


@pytest.mark.asyncio
async def test_illegal_symbols_sizes_and_authorization(env: _Env) -> None:
    await env.store.update("readonly", 5.0)

    def ops() -> None:
        conn = env.open()
        try:
            with pytest.raises(pyads.ADSError):
                conn.read_by_name("MAIN.missing", pyads.PLCTYPE_REAL)

            # 尺寸不符：按 BOOL(1 字节) 读 float32 变量 → 拒绝。
            handle = conn.get_handle("MAIN.setpoint")
            try:
                with pytest.raises(pyads.ADSError):
                    conn.read(ads_const.ADSIGRP_SYM_VALBYHND, handle, pyads.PLCTYPE_BOOL)
            finally:
                conn.release_handle(handle)

            # 授权：readonly 不在 allowed_writes → 拒绝且不更新。
            with pytest.raises(pyads.ADSError):
                conn.write_by_name("MAIN.readonly", 1.0)
        finally:
            conn.close()

    await asyncio.to_thread(ops)
    assert env.store.read("readonly").value == 5.0
    assert env.capture.events == []


@pytest.mark.asyncio
async def test_capture_failure_rejects_write_without_model_change(env: _Env) -> None:
    env.capture.fail = True

    def ops() -> None:
        conn = env.open()
        try:
            with pytest.raises(pyads.ADSError):
                conn.write_by_name("MAIN.counter", 11)
        finally:
            conn.close()

    await asyncio.to_thread(ops)
    assert env.store.read("counter").value is None
    assert env.capture.events == []


@pytest.mark.asyncio
async def test_device_notification_on_change(env: _Env) -> None:
    received: list[float] = []
    ready = threading.Event()

    def callback(notification: object, data: object) -> None:
        # pyads 回调约定为 (notification, data)；数据位于内存头偏移 16。
        header = ctypes.cast(notification, ctypes.POINTER(_NoteHeader)).contents
        raw = ctypes.string_at(ctypes.addressof(header) + 16, header.cbSampleSize)
        received.append(float(ctypes.c_float.from_buffer_copy(raw).value))
        ready.set()

    handles: list[tuple[int, int]] = []

    def subscribe() -> pyads.Connection:
        conn = env.open()
        handles.append(
            conn.add_device_notification(
                "MAIN.setpoint",
                pyads.NotificationAttrib(4, trans_mode=pyads.ADSTRANS_SERVERONCHA),
                callback,
            )
        )
        return conn

    def teardown(conn: pyads.Connection) -> None:
        for note_handle, user_handle in handles:
            conn.del_device_notification(note_handle, user_handle)
        conn.close()

    conn = await asyncio.to_thread(subscribe)
    try:
        await env.store.update("setpoint", 4.25)
        assert await asyncio.to_thread(ready.wait, 5)
        assert received[-1] == pytest.approx(4.25, abs=1e-3)

        ready.clear()
        await env.store.update("setpoint", 6.5)
        assert await asyncio.to_thread(ready.wait, 5)
        assert received[-1] == pytest.approx(6.5, abs=1e-3)
    finally:
        # 先注销再关闭（覆盖服务端 DeleteNotification 路径）。
        await asyncio.to_thread(teardown, conn)


@pytest.mark.asyncio
async def test_device_info_state_concurrency_and_reconnect(env: _Env) -> None:
    def one_session() -> str:
        conn = env.open()
        try:
            info = conn.read_device_info()
            assert info is not None and info[0] == "wind-hub"
            state = conn.read_state()
            assert state == (5, 0)  # ADSSTATE_RUN，无设备错误
            conn.write_by_name("MAIN.counter", 1)
            return "ok"
        finally:
            conn.close()

    results = await asyncio.gather(*(asyncio.to_thread(one_session) for _ in range(4)))
    assert results == ["ok"] * 4

    for _ in range(3):

        def quick() -> None:
            conn = env.open()
            try:
                conn.read_by_name("MAIN.counter", pyads.PLCTYPE_DINT)
            finally:
                conn.close()

        await asyncio.to_thread(quick)

    assert env.server.is_serving
    await env.server.stop()
    assert not env.server.is_serving

    env.server = DeviceAdsServer(
        host=_HOST,
        port=_TCP_PORT,
        target_net_id=_NET_ID,
        ams_port=_AMS_PORT,
        variables=_variables(),
        store=env.store,
        on_write=env.capture,
        allowed_writes=frozenset({"setpoint", "counter", "flag"}),
    )
    await env.server.start()

    def final() -> None:
        conn = env.open()
        try:
            assert conn.read_by_name("MAIN.counter", pyads.PLCTYPE_DINT) == 1
        finally:
            conn.close()

    try:
        await asyncio.to_thread(final)
    finally:
        await env.server.stop()


def _serve_ads_process(pipe: Connection) -> None:
    """独立进程承载生产 ADS 监听器，只通过管道交换就绪和写入计数。"""

    async def run() -> None:
        instance = _Env()
        await instance.start()
        try:
            pipe.send(os.getpid())
            if await asyncio.to_thread(pipe.recv) == "stop":
                pipe.send(instance.capture.events)
        finally:
            await instance.stop()
            pipe.close()

    asyncio.run(run())


@pytest.mark.real_service
def test_ads_independent_process_wire_and_reconnect() -> None:
    """实际 AMS/TCP 注册、值变更、注销、重连和独立对端写入核对。"""
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    process = context.Process(target=_serve_ads_process, args=(child,))
    process.start()
    child.close()
    ready = threading.Event()
    values: list[float] = []

    def changed(notification: object, data: object) -> None:
        header = ctypes.cast(notification, ctypes.POINTER(_NoteHeader)).contents
        if header.cbSampleSize == 4:
            value = ctypes.c_float.from_address(ctypes.addressof(header) + 16).value
            values.append(value)
            if value == 12.5:
                ready.set()

    try:
        assert parent.poll(10) and parent.recv() == process.pid != os.getpid()
        with pyads.Connection(_NET_ID, _AMS_PORT, ip_address=_HOST) as conn:
            conn.write_by_name("MAIN.setpoint", 1.25, pyads.PLCTYPE_REAL)
            handles = conn.add_device_notification(
                "MAIN.setpoint",
                pyads.NotificationAttrib(4, trans_mode=pyads.ADSTRANS_SERVERONCHA),
                changed,
            )
            try:
                conn.write_by_name("MAIN.setpoint", 12.5, pyads.PLCTYPE_REAL)
                assert ready.wait(5) and values[-1] == 12.5
            finally:
                conn.del_device_notification(*handles)
            conn.write_by_name("MAIN.setpoint", 25.0, pyads.PLCTYPE_REAL)
        with pyads.Connection(_NET_ID, _AMS_PORT, ip_address=_HOST) as reconnected:
            assert reconnected.read_by_name("MAIN.setpoint", pyads.PLCTYPE_REAL) == 25.0
        parent.send("stop")
        assert parent.poll(5)
        assert parent.recv() == [("setpoint", value) for value in (1.25, 12.5, 25.0)]
        assert 25.0 not in values
        process.join(5)
        assert process.exitcode == 0
    finally:
        parent.close()
        if process.is_alive():
            process.terminate()
            process.join(5)
        if process.is_alive():
            process.kill()
            process.join(5)


@pytest.mark.asyncio
@pytest.mark.reliability
@pytest.mark.parametrize("prefix", [b"", b"\x00\x00\x20", b"\x00\x00\x20\x00\x00\x00x"])
async def test_stop_with_connected_peer(env: _Env, prefix: bytes) -> None:
    reader, writer = await asyncio.open_connection(_HOST, _TCP_PORT)
    try:
        writer.write(prefix)
        await writer.drain()
        await asyncio.sleep(0.02)
        assert env.server._tasks
        await asyncio.wait_for(env.stop(), 2)
        assert not env.server._tasks
        assert await asyncio.wait_for(reader.read(), 1) == b""
        await env.stop()
        await env.start()
    finally:
        writer.close()
        await writer.wait_closed()
