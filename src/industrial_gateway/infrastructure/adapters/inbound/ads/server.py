"""Bounded ADS/AMS TCP Server backed by the Gateway variable store.

Implements standard ADS device, direct-index, symbol and batched scalar access.
The AMS endpoint is configured explicitly; this is not a pyads test server or
a substitute for a TwinCAT PLC router. Unsupported requests fail with ADS errors.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import struct
import time
from bisect import bisect_left
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from industrial_gateway.application.variable_store import Scalar, VariableStore, validate_value

_LOG = logging.getLogger(__name__)

_HEADER = struct.Struct("<6sH6sHHHIII")
_VALUE_FORMATS = {
    "bool": "?",
    "int8": "b",
    "uint8": "B",
    "int16": "h",
    "uint16": "H",
    "int32": "i",
    "uint32": "I",
    "int64": "q",
    "uint64": "Q",
    "float32": "f",
    "float64": "d",
}
_ADS_TYPES = {
    "bool": (33, "BOOL"),
    "int8": (16, "SINT"),
    "uint8": (17, "USINT"),
    "int16": (2, "INT"),
    "uint16": (18, "UINT"),
    "int32": (3, "DINT"),
    "uint32": (19, "UDINT"),
    "int64": (20, "LINT"),
    "uint64": (21, "ULINT"),
    "float32": (4, "REAL"),
    "float64": (5, "LREAL"),
}
_SYMBOL_GROUP = 0x4020
_HANDLE_BY_NAME = 0xF003
_VALUE_BY_HANDLE = 0xF005
_RELEASE_HANDLE = 0xF006
_INFO_BY_NAME = 0xF009
_SUM_READ = 0xF080
_SUM_WRITE = 0xF081
_MAX_FRAME = 1024 * 1024
_MAX_REQUESTS = 2048
_NOT_SUPPORTED = 0x0700
_NOT_FOUND = 0x0710
_INVALID_ADDRESS = 0x0702
_INVALID_SIZE = 0x0704
_DEVICE_NOT_READY = 0x0707
_ACCESS_DENIED = 0x0708


class AdsError(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(f"ADS error {code:#x}")
        self.code = code


@dataclass(frozen=True, slots=True)
class AdsBinding:
    point_id: str
    group: int
    offset: int
    size: int
    data_type: str
    symbol: str

    def encode(self, value: Scalar) -> bytes:
        validate_value(self.data_type, value)
        try:
            return struct.pack("<" + _VALUE_FORMATS[self.data_type], value)
        except (OverflowError, struct.error, TypeError) as exc:
            raise AdsError(_INVALID_SIZE) from exc

    def decode(self, payload: bytes) -> Scalar:
        if len(payload) != self.size:
            raise AdsError(_INVALID_SIZE)
        try:
            value: Scalar = struct.unpack("<" + _VALUE_FORMATS[self.data_type], payload)[0]
            validate_value(self.data_type, value)
            return value
        except (OverflowError, struct.error, TypeError, ValueError) as exc:
            raise AdsError(_INVALID_SIZE) from exc


@dataclass(slots=True)
class AdsNotification:
    group: int
    offset: int
    size: int
    mode: int
    cycle_ns: int
    last_at_ns: int = 0
    last_payload: bytes | None = None


class DeviceAdsServer:
    """One industrial AMS/TCP endpoint; command writes require mapped authorization."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        target_net_id: str,
        ams_port: int,
        variables: Mapping[str, Any],
        store: VariableStore,
        on_write: Callable[[str, Scalar], Awaitable[None]],
        allowed_writes: frozenset[str],
        read_stale_after_ms: int | None = None,
    ) -> None:
        parts = target_net_id.split(".")
        if len(parts) != 6:
            raise ValueError("ADS target AMS Net ID needs six octets")
        try:
            numbers = [int(part, 10) for part in parts]
        except ValueError as exc:
            raise ValueError("invalid target AMS Net ID") from exc
        if any(not 0 <= number <= 255 for number in numbers):
            raise ValueError("ADS target AMS Net ID octet out of range")
        if type(ams_port) is not int or not 1 <= ams_port <= 65535:
            raise ValueError("invalid ADS AMS port")
        self._net_id = bytes(numbers)
        self._ams_port = ams_port
        self._host = host
        self._port = port
        self._store = store
        self._read_stale_after_ms = read_stale_after_ms
        self._on_write = on_write
        self._allowed_writes = allowed_writes
        self._server: asyncio.AbstractServer | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._by_address: dict[tuple[int, int], AdsBinding] = {}
        self._by_symbol: dict[str, AdsBinding] = {}
        used: dict[int, list[tuple[int, int]]] = {}
        cursor = 0
        for name, variable in variables.items():
            data_type = variable.data_type
            if data_type not in _VALUE_FORMATS:
                raise ValueError(f"unsupported ADS scalar type at {name}: {data_type}")
            size = struct.calcsize("<" + _VALUE_FORMATS[data_type])
            address = variable.address
            symbol = address.get("symbol")
            if not isinstance(symbol, str) or not symbol.strip():
                raise ValueError(f"ADS point {name} requires symbol")
            group = address.get("index_group")
            offset = address.get("index_offset")
            if group is None and offset is None:
                group, offset = _SYMBOL_GROUP, cursor
                cursor += size
            elif type(group) is not int or type(offset) is not int:
                raise ValueError("ADS index address must be a complete integer pair")
            if not (0 <= group <= 0xFFFFFFFF and 0 <= offset <= 0xFFFFFFFF - size):
                raise ValueError("ADS index address out of range")
            if symbol in self._by_symbol:
                raise ValueError("ADS duplicate symbol")
            spans = used.setdefault(group, [])
            if any(offset < end and offset + size > start for start, end in spans):
                raise ValueError("ADS overlapping point addresses")
            spans.append((offset, offset + size))
            binding = AdsBinding(name, group, offset, size, data_type, symbol)
            self._by_symbol[symbol] = binding
            self._by_address[group, offset] = binding
        if not self._by_symbol:
            raise ValueError("ADS Server requires mapped variables")

        self._addresses = tuple(sorted(self._by_address))

    @property
    def is_serving(self) -> bool:
        return self._server is not None and self._server.is_serving()

    async def start(self) -> None:
        if self._server is not None:
            raise RuntimeError("ADS Server already running")
        self._server = await asyncio.start_server(
            self._client,
            self._host,
            self._port,
            limit=_MAX_FRAME + 38,
            backlog=64,
        )

    async def stop(self) -> None:
        server = self._server
        if server is None:
            return
        self._server = None
        server.close()
        tasks = tuple(self._tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await server.wait_closed()

    def _binding(self, group: int, offset: int, handles: dict[int, AdsBinding]) -> AdsBinding:
        if group == _VALUE_BY_HANDLE:
            binding = handles.get(offset)
        else:
            binding = self._by_address.get((group, offset))
        if binding is None:
            raise AdsError(_INVALID_ADDRESS)
        return binding

    def _read(self, group: int, offset: int, size: int, handles: dict[int, AdsBinding]) -> bytes:
        if not 0 < size <= _MAX_FRAME:
            raise AdsError(_INVALID_SIZE)
        now = datetime.now(UTC)
        if group == _VALUE_BY_HANDLE:
            binding = self._binding(group, offset, handles)
            if size != binding.size:
                raise AdsError(_INVALID_SIZE)
            sample = self._store.read(binding.point_id)
            value = sample.value
            if value is None or sample.stale(now, self._read_stale_after_ms):
                raise AdsError(_DEVICE_NOT_READY)
            return binding.encode(value)
        # A notification subscription may cover several contiguous point spans.
        end = offset + size
        first = bisect_left(self._addresses, (group, offset))
        stop = bisect_left(self._addresses, (group, end))
        if first == stop or self._addresses[first] != (group, offset):
            raise AdsError(_INVALID_ADDRESS)
        if self._by_address[group, offset].size > size:
            raise AdsError(_INVALID_ADDRESS)
        raw = bytearray(size)
        for index in range(first, stop):
            binding = self._by_address[self._addresses[index]]
            if binding.offset + binding.size > end:
                break
            sample = self._store.read(binding.point_id)
            value = sample.value
            if value is None or sample.stale(now, self._read_stale_after_ms):
                raise AdsError(_DEVICE_NOT_READY)
            begin = binding.offset - offset
            raw[begin : begin + binding.size] = binding.encode(value)
        return bytes(raw)

    async def _write(
        self, group: int, offset: int, value: bytes, handles: dict[int, AdsBinding]
    ) -> None:
        binding = self._binding(group, offset, handles)
        if not self._store.source_available() or binding.point_id not in self._allowed_writes:
            raise AdsError(_ACCESS_DENIED)
        decoded = binding.decode(value)
        try:
            await self._on_write(binding.point_id, decoded)
            await self._store.update(binding.point_id, decoded)
        except (ValueError, TypeError, RuntimeError) as exc:
            _LOG.warning("ADS control rejected for %s: %s", binding.point_id, exc)
            raise AdsError(_ACCESS_DENIED) from exc

    def _symbol_info(self, binding: AdsBinding) -> bytes:
        data_type, type_name = _ADS_TYPES[binding.data_type]
        name = binding.symbol.encode("utf-8")
        dtype = type_name.encode("ascii")
        comment = b""
        payload = name + b"\x00" + dtype + b"\x00" + comment + b"\x00"
        size = 30 + len(payload)
        return (
            struct.pack(
                "<IIIIIIHHH",
                size,
                binding.group,
                binding.offset,
                binding.size,
                data_type,
                0,
                len(name),
                len(dtype),
                len(comment),
            )
            + payload
        )

    def _resolve_name(self, payload: bytes) -> AdsBinding:
        if len(payload) > 4096:
            raise AdsError(_INVALID_SIZE)
        try:
            name = payload.split(b"\x00", 1)[0].decode("utf-8")
        except UnicodeError as exc:
            raise AdsError(_NOT_FOUND) from exc
        binding = self._by_symbol.get(name)
        if binding is None:
            raise AdsError(_NOT_FOUND)
        return binding

    def _sum_read(self, count: int, payload: bytes, handles: dict[int, AdsBinding]) -> bytes:
        if not 0 < count <= _MAX_REQUESTS or len(payload) != count * 12:
            raise AdsError(_INVALID_SIZE)
        codes = bytearray()
        values = bytearray()
        for group, offset, size in struct.iter_unpack("<III", payload):
            try:
                data = self._read(group, offset, size, handles)
                code = 0
            except AdsError as exc:
                data = bytes(size) if size <= _MAX_FRAME else b""
                code = exc.code
            codes.extend(struct.pack("<I", code))
            values.extend(data)
            if len(values) > _MAX_FRAME:
                raise AdsError(_INVALID_SIZE)
        return bytes(codes + values)

    async def _sum_write(self, count: int, payload: bytes, handles: dict[int, AdsBinding]) -> bytes:
        if not 0 < count <= _MAX_REQUESTS or len(payload) < count * 12:
            raise AdsError(_INVALID_SIZE)
        descriptors = list(struct.iter_unpack("<III", payload[: count * 12]))
        data_start = count * 12
        if sum(size for _, _, size in descriptors) != len(payload) - data_start:
            raise AdsError(_INVALID_SIZE)
        position = data_start
        result = bytearray()
        for group, offset, size in descriptors:
            if position + size > len(payload):
                raise AdsError(_INVALID_SIZE)
            try:
                await self._write(group, offset, payload[position : position + size], handles)
                code = 0
            except AdsError as exc:
                code = exc.code
            result.extend(struct.pack("<I", code))
            position += size
        if position != len(payload):
            raise AdsError(_INVALID_SIZE)
        return bytes(result)

    async def _request(
        self,
        command: int,
        payload: bytes,
        handles: dict[int, AdsBinding],
        subscriptions: dict[int, AdsNotification],
        next_handle: int,
    ) -> tuple[bytes, int]:
        if command == 6:
            if len(payload) < 24 or len(subscriptions) >= _MAX_REQUESTS:
                raise AdsError(_INVALID_SIZE)
            group, offset, size, mode, _delay, cycle = struct.unpack_from("<IIIIII", payload)
            if not 0 < size <= _MAX_FRAME or mode not in {3, 4}:
                raise AdsError(_NOT_SUPPORTED)
            # Bind only to known, fully mapped data spans.
            if group == _VALUE_BY_HANDLE:
                binding = self._binding(group, offset, handles)
                if size != binding.size:
                    raise AdsError(_INVALID_SIZE)
            elif not any(
                item.group == group
                and offset <= item.offset
                and item.offset + item.size <= offset + size
                for item in self._by_address.values()
            ):
                raise AdsError(_INVALID_ADDRESS)
            subscriptions[next_handle] = AdsNotification(
                group, offset, size, mode, max(10_000_000, min(cycle * 100, 60_000_000_000))
            )
            answer = struct.pack("<II", 0, next_handle)
            return answer, next_handle + 1
        if command == 7:
            if len(payload) != 4:
                raise AdsError(_INVALID_SIZE)
            handle = struct.unpack("<I", payload)[0]
            if subscriptions.pop(handle, None) is None:
                raise AdsError(_INVALID_ADDRESS)
            return struct.pack("<I", 0), next_handle
        if command == 1:
            return struct.pack("<IBBH16s", 0, 3, 1, 0, b"wind-hub"), next_handle
        if command == 4:
            return struct.pack("<IHH", 0, 5, 0), next_handle
        if command == 2:
            if len(payload) != 12:
                raise AdsError(_INVALID_SIZE)
            group, offset, size = struct.unpack("<III", payload)
            data = self._read(group, offset, size, handles)
            return struct.pack("<II", 0, len(data)) + data, next_handle
        if command == 3:
            if len(payload) < 12:
                raise AdsError(_INVALID_SIZE)
            group, offset, size = struct.unpack_from("<III", payload)
            if len(payload) != 12 + size:
                raise AdsError(_INVALID_SIZE)
            if group == _RELEASE_HANDLE:
                if size != 4:
                    raise AdsError(_INVALID_SIZE)
                handle = struct.unpack_from("<I", payload, 12)[0]
                if handles.pop(handle, None) is None:
                    raise AdsError(_INVALID_ADDRESS)
            else:
                await self._write(group, offset, payload[12:], handles)
            return struct.pack("<I", 0), next_handle
        if command == 9:
            if len(payload) < 16:
                raise AdsError(_INVALID_SIZE)
            group, offset, read_size, write_size = struct.unpack_from("<IIII", payload)
            if len(payload) != 16 + write_size or read_size > _MAX_FRAME:
                raise AdsError(_INVALID_SIZE)
            data = payload[16:]
            if group == _INFO_BY_NAME:
                answer = self._symbol_info(self._resolve_name(data))
            elif group == _HANDLE_BY_NAME:
                binding = self._resolve_name(data)
                handles[next_handle] = binding
                answer = struct.pack("<I", next_handle)
                next_handle += 1
            elif group == _SUM_READ:
                answer = self._sum_read(offset, data, handles)
            elif group == _SUM_WRITE:
                answer = await self._sum_write(offset, data, handles)
            else:
                if write_size:
                    await self._write(group, offset, data, handles)
                answer = self._read(group, offset, read_size, handles) if read_size else b""
            if len(answer) > read_size:
                raise AdsError(_INVALID_SIZE)
            return struct.pack("<II", 0, len(answer)) + answer, next_handle
        raise AdsError(_NOT_SUPPORTED)

    async def _notifications(
        self,
        writer: asyncio.StreamWriter,
        lock: asyncio.Lock,
        subscriptions: dict[int, AdsNotification],
        handles: dict[int, AdsBinding],
        client_id: bytes,
        client_port: int,
    ) -> None:
        while True:
            await asyncio.sleep(0.01)
            now_ns = time.time_ns()
            for handle, item in tuple(subscriptions.items()):
                if now_ns - item.last_at_ns < item.cycle_ns:
                    continue
                item.last_at_ns = now_ns
                try:
                    payload = self._read(item.group, item.offset, item.size, handles)
                except AdsError:
                    item.last_payload = None
                    continue
                if item.mode == 4 and item.last_payload == payload:
                    continue
                item.last_payload = payload
                filetime = now_ns // 100 + 116444736000000000
                stamp = struct.pack("<QI", filetime, 1)
                stamp += struct.pack("<II", handle, len(payload)) + payload
                # 通知流布局（Beckhoff AdsLib 解析契约）：
                #   length = 其后全部字节数（numStamps 字段 + stamp 段）
                #   numStamps = 1；stamp = 时间戳 + 样本数 + 样本(句柄+长度+数据)
                body = struct.pack("<I", 1) + stamp
                stream = struct.pack("<I", len(body)) + body
                message = (
                    _HEADER.pack(
                        client_id,
                        client_port,
                        self._net_id,
                        self._ams_port,
                        8,
                        0x0004,
                        len(stream),
                        0,
                        0,
                    )
                    + stream
                )
                async with lock:
                    writer.write(struct.pack("<HI", 0, len(message)) + message)
                    await asyncio.wait_for(writer.drain(), timeout=15)

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        assert task is not None
        self._tasks.add(task)
        handles: dict[int, AdsBinding] = {}
        subscriptions: dict[int, AdsNotification] = {}
        write_lock = asyncio.Lock()
        notify_task: asyncio.Task[None] | None = None
        next_handle = 1
        try:
            if self._server is None or len(self._tasks) > 64:
                return
            while True:
                tcp = await reader.readexactly(6)
                reserved, frame_size = struct.unpack("<HI", tcp)
                if reserved or not 32 <= frame_size <= _MAX_FRAME:
                    break
                frame = await asyncio.wait_for(reader.readexactly(frame_size), timeout=15)
                (
                    target_id,
                    target_port,
                    source_id,
                    source_port,
                    command,
                    state,
                    size,
                    _error,
                    invoke,
                ) = _HEADER.unpack_from(frame)
                if (
                    target_id != self._net_id
                    or target_port != self._ams_port
                    or size != frame_size - 32
                    or state & 1
                ):
                    break
                try:
                    result, next_handle = await self._request(
                        command, frame[32:], handles, subscriptions, next_handle
                    )
                except AdsError as exc:
                    if command in {2, 9}:
                        result = struct.pack("<II", exc.code, 0)
                    else:
                        result = struct.pack("<I", exc.code)
                answer = (
                    _HEADER.pack(
                        source_id,
                        source_port,
                        target_id,
                        target_port,
                        command,
                        0x0005,
                        len(result),
                        0,
                        invoke,
                    )
                    + result
                )
                async with write_lock:
                    writer.write(struct.pack("<HI", 0, len(answer)) + answer)
                    await asyncio.wait_for(writer.drain(), timeout=15)
                if subscriptions and notify_task is None:
                    notify_task = asyncio.create_task(
                        self._notifications(
                            writer, write_lock, subscriptions, handles, source_id, source_port
                        ),
                        name="ads-device-notifications",
                    )
        except asyncio.CancelledError:
            raise
        except asyncio.IncompleteReadError:
            pass
        except (OSError, TimeoutError, ValueError, struct.error):
            _LOG.warning("ADS client disconnected on malformed or timed-out request")
        finally:
            if notify_task is not None:
                notify_task.cancel()
                await asyncio.gather(notify_task, return_exceptions=True)
            subscriptions.clear()
            handles.clear()
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()
            self._tasks.discard(task)
