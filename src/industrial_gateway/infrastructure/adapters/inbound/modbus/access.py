"""Modbus 请求上下文：逐请求传播 bit 区间并串行处理 PDU。"""

from __future__ import annotations

import asyncio
import logging
import struct
from collections.abc import Callable
from contextvars import ContextVar
from time import monotonic
from typing import Any, cast

from pymodbus.constants import ExcCodes
from pymodbus.exceptions import NoSuchIdException
from pymodbus.pdu import ExceptionResponse, ModbusPDU
from pymodbus.server import ModbusTcpServer
from pymodbus.server.requesthandler import ServerRequestHandler

from industrial_gateway.application.forwarding import control_deadline

_READ = struct.Struct(">HHHBBHH")

_request_bit_span: ContextVar[tuple[int, int] | None] = ContextVar(
    "gateway_request_bit_span", default=None
)


def request_bit_span() -> tuple[int, int] | None:
    """返回请求的真实 bit 区间，防止字对齐扩大失效检查范围。"""
    return _request_bit_span.get()


class _GatewayRequestHandler(ServerRequestHandler):
    """TCP 分帧后逐请求串行分发，避免库丢弃同段后续事务。"""

    def __init__(
        self,
        owner: GatewayTcpServer,
        trace_packet: Callable[[bool, bytes], bytes] | None,
        trace_pdu: Callable[[bool, ModbusPDU], ModbusPDU] | None,
        trace_connect: Callable[[bool], None] | None,
    ) -> None:
        super_init = cast(Callable[..., None], super().__init__)
        super_init(owner, trace_packet, trace_pdu, trace_connect)
        self._owner = owner
        self._tcp_pending = bytearray()
        self._frame_deadline: float | None = None
        self._request_queue: asyncio.Queue[
            tuple[ModbusPDU, tuple[Any, ...] | None, float | None]
        ] = asyncio.Queue(maxsize=64)
        self._worker: asyncio.Task[None] | None = None

    def _admit(self) -> bool:
        # 套接字回调可能先于超时定时器运行，禁止先消费第一条旧报文。
        if self._owner.accepting():
            return True
        if self.transport:
            self.transport.close()
        return False

    def callback_connected(self) -> None:
        if self._admit():
            super().callback_connected()

    def _answer_read(self, frame: bytes) -> bool:
        """仅空闲连接可直接读连续寄存器，不能越过已排队的控制写。"""
        reader = self._owner.read_registers
        if (
            reader is None
            or len(frame) != _READ.size
            or self.transport is None
            or self.recv_buffer
            or not self._request_queue.empty()
            or (self._worker is not None and not self._worker.done())
        ):
            return False
        _, protocol, length, unit, function, address, count = _READ.unpack(frame)
        if protocol or length != 6 or function not in (3, 4):
            return False
        data = reader(unit, function, address, count)
        if data is None:
            return False
        cast(asyncio.WriteTransport, self.transport).write(
            frame[:4] + bytes((0, len(data) + 3, unit, function, len(data))) + data
        )
        return True

    def datagram_received(self, data: bytes, addr: tuple[Any, ...] | None) -> None:
        if not self._admit():
            return
        # 单段整帧无须经过重组缓冲，分段与粘包仍共用顺序解析器。
        if not self._tcp_pending and self._answer_read(data):
            return
        # 同一批字节共享到达时刻，跨段帧保留首段期限。
        budget = self._owner.write_budget
        deadline = None if budget is None else asyncio.get_running_loop().time() + budget
        if not self._tcp_pending:
            self._frame_deadline = deadline
        self._tcp_pending.extend(data)
        if len(self._tcp_pending) > 65536:
            self._tcp_pending.clear()
            if self.transport:
                self.transport.close()
            return
        while len(self._tcp_pending) >= 7:
            length = int.from_bytes(self._tcp_pending[4:6], "big")
            if not 2 <= length <= 254:
                self._tcp_pending.clear()
                if self.transport:
                    self.transport.close()
                return
            frame_size = 6 + length
            if len(self._tcp_pending) < frame_size:
                break
            frame = bytes(self._tcp_pending[:frame_size])
            del self._tcp_pending[:frame_size]
            if self._answer_read(frame):
                self._frame_deadline = deadline
                continue
            super().datagram_received(frame, addr)
            self._frame_deadline = deadline

    def callback_data(self, data: bytes, addr: tuple[Any, ...] | None = None) -> int:
        cut = super().callback_data(data, addr)
        if self.last_pdu is not None:
            try:
                self._request_queue.put_nowait(
                    (self.last_pdu, self.last_addr, self._frame_deadline)
                )
            except asyncio.QueueFull:
                # 已入队请求可能执行完成；仅拒绝继续接收新请求。
                if self.transport:
                    self.transport.close()
                return cut
            if self._worker is None or self._worker.done():
                self._worker = asyncio.create_task(self._run_queue())
        return cut

    def handle_later(self) -> None:
        # 已在 callback_data 中复制请求，取消父类的延后共享字段读取。
        return

    async def _run_queue(self) -> None:
        while not self._request_queue.empty() and self._admit():
            pdu, addr, deadline = self._request_queue.get_nowait()
            token = control_deadline.set(deadline)
            try:
                await self._handle_one(pdu, addr)
            finally:
                control_deadline.reset(token)

    async def _handle_one(self, pdu: ModbusPDU, addr: tuple[Any, ...] | None) -> None:
        # 来源身份绑定本次请求，PDU 与事务 ID 都是局部变量。
        bit_span: tuple[int, int] | None = None
        bit_count: int | None = None
        if pdu.function_code in {1, 2, 5, 15}:
            bit_address = getattr(pdu, "address", None)
            if pdu.function_code == 5:
                bit_count = 1
            elif pdu.function_code == 15:
                values = getattr(pdu, "bits", None)
                bit_count = len(values) if values is not None else getattr(pdu, "count", None)
            else:
                bit_count = getattr(pdu, "count", None)
            if isinstance(bit_address, int) and isinstance(bit_count, int) and bit_count > 0:
                bit_span = (bit_address, bit_count)
        bit_token = _request_bit_span.set(bit_span)
        try:
            try:
                response = await pdu.datastore_update(self.server.context, pdu.dev_id)
            except (NoSuchIdException, KeyError):
                response = ExceptionResponse(pdu.function_code, ExcCodes.GATEWAY_NO_RESPONSE)
            except Exception:
                response = ExceptionResponse(pdu.function_code, ExcCodes.DEVICE_FAILURE)
            response.transaction_id = pdu.transaction_id
            response.dev_id = pdu.dev_id
            send_response = cast(
                Callable[[ModbusPDU, tuple[Any, ...] | None], None], self.server_send
            )
            send_response(response, addr)
        finally:
            _request_bit_span.reset(bit_token)

    def callback_disconnected(self, exc: Exception | None) -> None:
        # 断开连接时取消尚未处理的请求；已经捕获的工业控制写事件
        # 由独立 Commander 转发器持有，已提交但无回执时标记 UNKNOWN。
        if self._worker is not None:
            self._worker.cancel()
            self._worker = None
        while not self._request_queue.empty():
            self._request_queue.get_nowait()
        self._tcp_pending.clear()
        super().callback_disconnected(exc)


class GatewayTcpServer(ModbusTcpServer):
    """一次绑定对应一代监听，超时后只允许生命周期管理器创建新一代。"""

    read_registers: Callable[[int, int, int, int], bytes | None] | None = None
    write_budget: float | None = None
    _deadline: float | None = None
    _timer: asyncio.TimerHandle | None = None
    _retired = False

    def arm(self, timeout_ms: int) -> None:
        """仅在事件循环能按时运行时续期，业务请求不能刷新心跳。"""
        budget = timeout_ms / 1000
        self._deadline = monotonic() + budget
        self._timer = asyncio.get_running_loop().call_later(
            min(0.5, budget / 4), self._heartbeat, timeout_ms
        )

    def _heartbeat(self, timeout_ms: int) -> None:
        if self.accepting():
            self.arm(timeout_ms)

    def accepting(self) -> bool:
        if not self._retired and self._deadline is not None and monotonic() >= self._deadline:
            self._retired = True
            logging.getLogger(__name__).warning(
                "Modbus control listener stalled, retiring old sessions: %s",
                self.comm_params.source_address,
            )
        return not self._retired

    def retire(self) -> None:
        self._retired = True
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def callback_new_connection(self) -> ServerRequestHandler:
        return _GatewayRequestHandler(self, self.trace_packet, self.trace_pdu, self.trace_connect)
