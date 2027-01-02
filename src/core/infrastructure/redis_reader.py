"""Bounded RESP2 reader for exact collection keys."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Sequence

from contracts.redis_frame import Result, prepare, project
from core.configuration.redis_layout import ReadLayouts


class RedisStateError(ValueError):
    """Redis payload does not satisfy the configured point contract."""


def _command(*parts: str | bytes) -> bytes:
    chunks = [f"*{len(parts)}\r\n".encode("ascii")]
    for part in parts:
        value = part if isinstance(part, bytes) else part.encode("utf-8")
        chunks.extend((f"${len(value)}\r\n".encode("ascii"), value, b"\r\n"))
    return b"".join(chunks)


class RedisReader:
    """精确读取配置代内的设备键，整批受同一超时约束。"""

    def __init__(
        self, endpoint: str, *, timeout_s: float, password: str | None = None, db_index: int = 0
    ) -> None:
        host, sep, port = endpoint.rpartition(":")
        if not sep or not host or not port.isdecimal() or not 1 <= int(port) <= 65535:
            raise RedisStateError("Redis endpoint must be host:port")
        if not math.isfinite(timeout_s) or timeout_s <= 0:
            raise RedisStateError("invalid Redis read timeout")
        self._host, self._port, self._timeout = host, int(port), timeout_s
        if type(db_index) is not int or db_index < 0:
            raise RedisStateError("invalid Redis database index")
        self._db_index = db_index
        self._password = password
        self._last_keys: tuple[str, ...] = ()
        self._request = b""
        self._lock = asyncio.Lock()
        self._connection: tuple[asyncio.StreamReader, asyncio.StreamWriter] | None = None
        self.layouts: ReadLayouts | None = None

    async def _line(self, reader: asyncio.StreamReader) -> bytes:
        value = await reader.readline()
        if not value.endswith(b"\r\n"):
            raise RedisStateError("incomplete Redis response")
        if value.startswith(b"-"):
            raise RedisStateError("Redis returned an error")
        return value[:-2]

    async def _bulk(self, reader: asyncio.StreamReader) -> bytes | None:
        header = await self._line(reader)
        if not header.startswith(b"$"):
            raise RedisStateError("unexpected Redis bulk response")
        length = int(header[1:])
        if length == -1:
            return None
        if not 0 <= length <= 1_048_576:
            raise RedisStateError("Redis sample too large")
        value = await reader.readexactly(length + 2)
        if not value.endswith(b"\r\n"):
            raise RedisStateError("corrupt Redis bulk payload")
        return value[:-2]

    async def _select(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """认证和逻辑库选择均为连接级状态，失败时禁止回落到默认库。"""
        if self._password is not None:
            writer.write(_command("AUTH", self._password))
            await writer.drain()
            if await self._line(reader) != b"+OK":
                raise RedisStateError("Redis authentication failed")
        if self._db_index:
            writer.write(_command("SELECT", str(self._db_index)))
            await writer.drain()
            if await self._line(reader) != b"+OK":
                raise RedisStateError("Redis database selection failed")

    async def ping(self) -> None:
        async with asyncio.timeout(self._timeout):
            await self._ping()

    async def _ping(self) -> None:
        """Probe the real configured Redis dependency without fabricating sample health."""
        reader, writer = await asyncio.open_connection(self._host, self._port)
        try:
            await self._select(reader, writer)
            writer.write(_command("PING"))
            await writer.drain()
            if await self._line(reader) != b"+PONG":
                raise RedisStateError("Redis did not acknowledge PING")
        finally:
            writer.close()
            owner = asyncio.current_task()
            if owner is None or not owner.cancelling():
                await writer.wait_closed()

    async def read_points(self, keys: tuple[str, ...]) -> Sequence[Result]:
        physical, selections = (
            self.layouts.requests[keys] if self.layouts is not None else prepare(keys)
        )
        return project(keys, await self.mget(physical), selections)

    async def mget(self, keys: tuple[str, ...]) -> list[bytes | None]:
        async with asyncio.timeout(self._timeout):
            async with self._lock:
                try:
                    return await self._mget(keys)
                except BaseException:
                    self.close()
                    raise

    def close(self) -> None:
        """超时或取消后丢弃该字节流，防止迟到回复被下一轮误读。"""
        if self._connection is not None:
            self._connection[1].close()
            self._connection = None

    async def _mget(self, keys: tuple[str, ...]) -> list[bytes | None]:
        """只读精确键，不扫描，也不从其他逻辑库回退。"""
        if not keys or len(keys) > 4096:
            raise RedisStateError("duplicate or invalid Redis point selection")
        if keys != self._last_keys:
            if len(set(keys)) != len(keys):
                raise RedisStateError("duplicate or invalid Redis point selection")
            self._request = _command("MGET", *keys)
            self._last_keys = tuple(keys)
        # 只复用请求字节，不能跨并发读取借用后一次调用的键或数据。
        request = self._request
        reader, writer = await self._stream()
        writer.write(request)
        await writer.drain()
        header = await self._line(reader)
        if not header.startswith(b"*") or int(header[1:]) != len(keys):
            raise RedisStateError("Redis MGET length mismatch")
        return [await self._bulk(reader) for _ in keys]

    async def _stream(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        if (
            self._connection is None
            or self._connection[0].at_eof()
            or self._connection[1].is_closing()
        ):
            self.close()
            self._connection = await asyncio.open_connection(self._host, self._port)
            await self._select(*self._connection)
        return self._connection

    async def eval_int(self, script: str, keys: tuple[str, ...], *args: str | bytes) -> int:
        """串行提交写权和设备帧脚本，超时丢弃连接，避免串用回执。"""
        async with asyncio.timeout(self._timeout):
            async with self._lock:
                try:
                    reader, writer = await self._stream()
                    writer.write(_command("EVAL", script, str(len(keys)), *keys, *args))
                    await writer.drain()
                    reply = await self._line(reader)
                    if not reply.startswith(b":"):
                        raise RedisStateError("unexpected Redis script reply")
                    return int(reply[1:])
                except BaseException:
                    self.close()
                    raise
