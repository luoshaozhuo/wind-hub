"""一次性 Modbus TCP 会话；由 PyModbus 负责 TID 与收包关联。"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, TypeVar

from pymodbus.client import AsyncModbusTcpClient

from core.application.errors import ProtocolConnectionError, ProtocolError
from core.application.protocol_contract import WriteOutcome
from core.application.write_window import may_send
from core.infrastructure.protocol.dispatch import mark_handoff

from .config import ModbusConfig

_T = TypeVar("_T")
_LOG = logging.getLogger(__name__)


class _ModbusCommandNotSentError(ProtocolConnectionError):
    """请求未进入 PyModbus 原生事务，确认没有发送。"""


class _ModbusIllegalDataAddressError(ProtocolError):
    """Server explicitly rejected a register span containing an invalid address."""


class _BitRead(list[bool]):
    """保留本次 FC01/02 返回的数据区，禁止由布尔值反推原始字节。"""

    def __init__(self, values: Sequence[bool], payload: bytes) -> None:
        super().__init__(values)
        self.payload = payload


class _ModbusSession:
    """独占一个客户端；不对正常读写增加外部串行锁。"""

    def __init__(self, config: ModbusConfig) -> None:
        self._endpoint = (config.host, config.port)
        self._bit_frames: dict[int, bytes] = {}
        self._ready = asyncio.Event()
        self._client = AsyncModbusTcpClient(
            config.host,
            port=config.port,
            timeout=config.timeout,
            retries=0,
            trace_packet=self._trace_packet,
            trace_connect=self._trace_connect,
            reconnect_delay=0.0,
        )
        self._closing = False
        self._closed = False
        self._active: set[asyncio.Task[Any]] = set()
        self._close_task: asyncio.Task[None] | None = None

    def _trace_connect(self, connected: bool) -> None:
        if connected:
            self._ready.set()

    def _trace_packet(self, sending: bool, packet: bytes) -> bytes:
        """只旁路复制完整响应的数据区，事务完成仍由 PyModbus 判定。"""
        if len(packet) >= 8 and _LOG.isEnabledFor(logging.DEBUG):
            _LOG.debug(
                "Modbus endpoint=%s tid=%d unit=%d fc=%d direction=%s monotonic_ns=%d",
                self._endpoint,
                int.from_bytes(packet[:2], "big"),
                packet[6],
                packet[7],
                "send" if sending else "receive",
                time.monotonic_ns(),
            )
        if sending:
            mark_handoff()
            self._bit_frames.pop(int.from_bytes(packet[:2], "big"), None)
        elif len(packet) >= 10 and packet[7] in (1, 2):
            length = int.from_bytes(packet[4:6], "big")
            if packet[2:4] == b"\0\0" and length == 3 + packet[8] and len(packet) >= 6 + length:
                tid = int.from_bytes(packet[:2], "big")
                if len(self._bit_frames) >= 32:
                    self._bit_frames.pop(next(iter(self._bit_frames)))
                self._bit_frames[tid] = packet[6 : 6 + length]
        return packet

    def is_open(self) -> bool:
        return not self._closing and self._client.connected

    @property
    def closed(self) -> bool:
        return self._closed

    async def open(self, *, for_control: bool) -> None:
        async def connect_client() -> None:
            if not await self._client.connect():
                raise ProtocolConnectionError("Modbus TCP connection refused")

        task = asyncio.create_task(connect_client())
        self._active.add(task)

        def settle(done: asyncio.Task[None]) -> None:
            self._active.discard(done)
            if done.cancelled() or done.exception() is not None:
                self.invalidate()
            self._ready.set()

        task.add_done_callback(settle)
        try:
            # PyModbus 已在连接回调前初始化传输与事务号，connect 返回前仍有固定等待。
            # 只在连接可用时开放读写，原生建链任务仍由会话持有直至收束。
            if for_control:
                await self._ready.wait()
            else:
                await asyncio.shield(task)
            if task.done():
                task.result()
            if not self.is_open():
                raise ProtocolConnectionError("Modbus TCP connection closed during setup")
        except BaseException:
            # 建链被取消后仍由 Session 追踪真实结果，随后再关闭资源。
            self.invalidate()
            await asyncio.shield(self._start_close())
            raise

    async def _execute(self, request: Callable[[AsyncModbusTcpClient], Awaitable[_T]]) -> _T:
        """跟踪协议事务，取消调用方时继续收敛底层请求。"""

        # Task 保存底层事务所有权；取消调用方不会误认为网络请求已停止。
        async def invoke() -> _T:
            # 任务排队期间发生 close/cancel 时，不允许迟到提交请求。
            if not self.is_open():
                raise _ModbusCommandNotSentError("Modbus session closed before submission")
            return await request(self._client)

        task = asyncio.create_task(invoke())
        self._active.add(task)

        def settle(_: asyncio.Future[_T]) -> None:
            self._active.discard(task)
            if not task.cancelled():
                task.exception()

        task.add_done_callback(settle)
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            # 请求可能已提交：旧会话不可复用，禁止自动重试。
            self.invalidate()
            raise
        except _ModbusCommandNotSentError:
            raise
        except Exception as exc:
            # 业务异常响应以响应对象返回；没有收到可信响应属于连接错误。
            self.invalidate()
            raise ProtocolConnectionError(f"Modbus transaction failed: {exc}") from exc

    async def read(
        self, register_type: str, address: int, count: int, slave_id: int
    ) -> Sequence[object]:
        """执行一次 FC01～FC04，并校验响应结构。"""

        async def request(client: AsyncModbusTcpClient) -> Any:
            if register_type == "coil":
                return await client.read_coils(address, count=count, device_id=slave_id)
            if register_type == "discrete_input":
                return await client.read_discrete_inputs(address, count=count, device_id=slave_id)
            if register_type == "holding":
                return await client.read_holding_registers(address, count=count, device_id=slave_id)
            if register_type == "input":
                return await client.read_input_registers(address, count=count, device_id=slave_id)
            raise ValueError(f"unsupported Modbus read area: {register_type}")

        response = await self._execute(request)
        expected = {"coil": 1, "discrete_input": 2, "holding": 3, "input": 4}[register_type]
        if response.isError():
            if getattr(response, "exception_code", None) == 2:
                raise _ModbusIllegalDataAddressError(
                    f"Modbus {register_type} read exception response: IllegalDataAddress"
                )
            raise ProtocolError(f"Modbus {register_type} read exception response")
        if getattr(response, "function_code", None) != expected:
            self.invalidate()
            raise ProtocolConnectionError("Modbus read function code mismatch")
        field = "bits" if register_type in ("coil", "discrete_input") else "registers"
        raw = getattr(response, field, None)
        if not isinstance(raw, list | tuple) or len(raw) < count:
            self.invalidate()
            raise ProtocolConnectionError("Modbus read response incomplete")
        if register_type in ("coil", "discrete_input"):
            frame = self._bit_frames.pop(getattr(response, "transaction_id", -1), b"")
            size = (count + 7) // 8
            if (
                frame[:3] == bytes((slave_id, expected, size))
                and len(frame) == size + 3
                and all(bool(frame[3 + i // 8] & (1 << (i % 8))) == raw[i] for i in range(count))
            ):
                return _BitRead(raw[:count], frame[3:])
            # 没有可验证的原帧时只提供协议值，RAW 仍按原规则拒绝。
            return raw[:count]
        if len(raw) != count:
            self.invalidate()
            raise ProtocolConnectionError("Modbus register response length mismatch")
        return raw

    async def write(
        self,
        register_type: str,
        address: int,
        values: Sequence[int | bool],
        slave_id: int,
    ) -> tuple[WriteOutcome, str | None]:
        """执行单个 FC05/06/16 事务；未知结果不得自动重发。"""
        count = len(values)
        if not count or register_type not in ("coil", "holding"):
            raise ValueError("invalid Modbus write request")
        expected = 5 if register_type == "coil" else 6 if count == 1 else 16
        if register_type == "coil" and count != 1:
            raise ValueError("multi-coil write is unsupported")

        async def request(client: AsyncModbusTcpClient) -> Any:
            if not may_send():
                raise _ModbusCommandNotSentError("expired before Modbus submission")
            if expected == 5:
                return await client.write_coil(address, bool(values[0]), device_id=slave_id)
            if expected == 6:
                return await client.write_register(address, int(values[0]), device_id=slave_id)
            return await client.write_registers(
                address, [int(value) for value in values], device_id=slave_id
            )

        try:
            response = await self._execute(request)
        except asyncio.CancelledError:
            raise
        except _ModbusCommandNotSentError as exc:
            return WriteOutcome.CONFIRMED_FAILURE, str(exc)
        except ProtocolConnectionError as exc:
            return WriteOutcome.UNKNOWN, str(exc)

        if response.isError():
            code = getattr(response, "exception_code", None)
            outcome = WriteOutcome.CONFIRMED_FAILURE if code in (1, 2, 3) else WriteOutcome.UNKNOWN
            return outcome, f"Modbus exception code: {code}"
        if (
            getattr(response, "function_code", None) != expected
            or getattr(response, "address", None) != address
        ):
            self.invalidate()
            return WriteOutcome.UNKNOWN, "Modbus write response mismatch"
        if expected == 16:
            valid = getattr(response, "count", None) == count
        elif expected == 5:
            valid = getattr(response, "bits", None) == [bool(values[0])]
        else:
            valid = getattr(response, "registers", None) == [int(values[0])]
        if not valid:
            self.invalidate()
            return WriteOutcome.UNKNOWN, "Modbus write echo mismatch"
        return WriteOutcome.CONFIRMED_SUCCESS, None

    def invalidate(self) -> None:
        self._closing = True
        self._start_close()

    def _start_close(self) -> asyncio.Task[None]:
        if self._close_task is None:
            task = asyncio.create_task(self._close())

            def settle(done: asyncio.Task[None]) -> None:
                if not done.cancelled():
                    done.exception()

            task.add_done_callback(settle)
            self._close_task = task
        return self._close_task

    async def close(self) -> None:
        self._closing = True
        await asyncio.shield(self._start_close())

    async def _close(self) -> None:
        if self._closed:
            return
        self._closing = True
        # 原生 API 的在途调用由自身 Task 收敛；不提前丢失所有权。
        while self._active:
            await asyncio.gather(*tuple(self._active), return_exceptions=True)
        self._client.close()
        self._closed = True
