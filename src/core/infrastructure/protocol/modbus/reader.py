"""采集专用 Modbus TCP 单在途只读连接。"""

from __future__ import annotations

import asyncio
import contextlib
import struct
from collections.abc import Sequence
from typing import Never

from core.application.errors import ProtocolConnectionError, ProtocolError

from .config import ModbusConfig
from .session import _BitRead, _ModbusIllegalDataAddressError

_REQUEST = struct.Struct(">HHHBBHH")
_HEADER = struct.Struct(">HHHBB")
_FUNCTION = {"coil": 1, "discrete_input": 2, "holding": 3, "input": 4}


class PollSession:
    """只供 Collector 使用。拒绝错序响应，超时或取消后关闭连接。"""

    def __init__(self, config: ModbusConfig):
        self.config = config
        self.lock = asyncio.Lock()
        self.tid = 0
        self.writer: asyncio.StreamWriter | None = None
        self.reader: asyncio.StreamReader

    async def open(self, *, for_control: bool) -> None:
        try:
            async with asyncio.timeout(self.config.timeout):
                self.reader, self.writer = await asyncio.open_connection(
                    self.config.host, self.config.port
                )
        except OSError as exc:
            raise ProtocolConnectionError("Modbus connect failed") from exc

    def is_open(self) -> bool:
        return self.writer is not None and not self.writer.is_closing() and not self.reader.at_eof()

    async def close(self) -> None:
        writer, self.writer = self.writer, None
        if writer is not None:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()

    async def write(
        self, register_type: str, address: int, values: Sequence[int | bool], slave_id: int
    ) -> Never:
        raise ProtocolError("Collector connection is read-only")

    async def read(
        self, register_type: str, address: int, count: int, slave_id: int
    ) -> Sequence[int | bool]:
        data = await self.read_payload(register_type, address, count, slave_id)
        if register_type in ("coil", "discrete_input"):
            return _BitRead([bool(data[i // 8] & (1 << (i % 8))) for i in range(count)], data)
        return struct.unpack(f">{count}H", data)

    async def read_payload(
        self, register_type: str, address: int, count: int, slave_id: int
    ) -> bytes:
        """严格验证响应头与数据长度，再交付连续原始数据区。"""
        fc = _FUNCTION[register_type]
        if not 1 <= count <= (2000 if fc <= 2 else 125) or not 0 <= address <= 65536 - count:
            raise ValueError("invalid Modbus read range")
        size = (count + 7) // 8 if fc <= 2 else 2 * count
        async with self.lock:
            writer = self.writer
            if writer is None or not self.is_open():
                raise ProtocolConnectionError("Modbus disconnected")
            self.tid = self.tid % 65535 + 1
            try:
                async with asyncio.timeout(self.config.timeout):
                    writer.write(_REQUEST.pack(self.tid, 0, 6, slave_id, fc, address, count))
                    tid, protocol, length, unit, code = _HEADER.unpack(
                        await self.reader.readexactly(8)
                    )
                    if tid != self.tid or protocol or unit != slave_id:
                        raise ValueError("Modbus transaction mismatch")
                    if code == fc | 128 and length == 3:
                        error = await self.reader.readexactly(1)
                        if error == b"\x02":
                            raise _ModbusIllegalDataAddressError("IllegalDataAddress")
                        raise ProtocolError(f"Modbus exception {error[0]}")
                    if code != fc or length != size + 3:
                        raise ValueError("invalid Modbus response")
                    data = await self.reader.readexactly(size + 1)
                    if data[0] != size:
                        raise ValueError("invalid Modbus byte count")
            except asyncio.CancelledError:
                writer.close()
                raise
            except (OSError, EOFError, ValueError, struct.error) as exc:
                writer.close()
                raise ProtocolConnectionError(f"Modbus read failed: {exc}") from exc
            return data[1:]
