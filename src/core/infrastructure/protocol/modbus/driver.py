"""Modbus TCP ProtocolPort；组织测点读写，协议事务交由 Session。"""

from __future__ import annotations

import asyncio
import logging
import math
import struct
import time
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import pairwise

from core.application.errors import (
    ConfigError,
    ProtocolCapabilityError,
    ProtocolConnectionError,
    ProtocolError,
)
from core.application.port import ListenHandle, ProtocolSampleCallback, SubscriptionHandle
from core.application.protocol_contract import (
    ConnectionHealth,
    InterrogationRequest,
    PointTableIssue,
    PointTableUpdateResult,
    PointTableUpdateStatus,
    ProtocolCapability,
    ProtocolSample,
    ProtocolWrite,
    ProtocolWriteResult,
    Quality,
    WriteOutcome,
)
from core.application.sample_columns import DiagnosticRows, SampleColumns
from core.domain import ConnectionEndpoint, PointAccess, PointTable, ProtocolOptions
from core.infrastructure.protocol.dispatch import observe_dispatch
from core.infrastructure.protocol.mapping_barrier import MappingBarrier

from .codec import _encode_coil, _encode_registers
from .config import parse_modbus_config
from .mapping import ModbusPoint, group_consecutive_reads, parse_modbus_point
from .reader import PollSession
from .session import _BitRead, _ModbusIllegalDataAddressError, _ModbusSession

_READ_ONLY = frozenset({"discrete_input", "input"})


@dataclass(frozen=True, slots=True)
class _FloatBlock:
    """已验证连续地址、字序和目标列序，可整块解码。"""

    span: slice
    words: struct.Struct
    values: struct.Struct
    offsets: tuple[int, ...]
    sizes: tuple[int, ...]
    qualities: tuple[str, ...]


def _compile_block(group: Sequence[ModbusPoint], positions: dict[str, int]) -> _FloatBlock | None:
    base = group[0].address
    start = positions[group[0].point_id]
    if not all(
        p.data_type == "float32"
        and p.count == 2
        and p.word_order == "big_endian"
        and p.address == base + 2 * j
        and positions[p.point_id] == start + j
        for j, p in enumerate(group)
    ):
        return None
    n = len(group)
    return _FloatBlock(
        slice(start, start + n),
        struct.Struct(f">{2 * n}H"),
        struct.Struct(f">{n}f"),
        tuple(range(0, 4 * n, 4)),
        (4,) * n,
        ("good",) * n,
    )


class ModbusDriver:
    """一个 endpoint 对应一个当前 Session；不持有第三方请求锁。"""

    _block_owner: tuple[tuple[ModbusPoint, ...], ...] | None = None
    _blocks: tuple[_FloatBlock | None, ...] = ()

    def __init__(
        self,
        endpoint: ConnectionEndpoint,
        point_table: PointTable,
        protocol_options: ProtocolOptions,
    ) -> None:
        self._config = parse_modbus_config(endpoint, protocol_options)
        self._points: dict[str, ModbusPoint] = {}
        self._point_table_id = ""
        self._readable: frozenset[str] = frozenset()
        self._writable: frozenset[str] = frozenset()
        self._health_point_id: str | None = None
        self._read_plan_cache: OrderedDict[tuple[str, ...], tuple[tuple[ModbusPoint, ...], ...]] = (
            OrderedDict()
        )
        self._session: _ModbusSession | PollSession | None = None
        self._lifecycle = asyncio.Lock()
        self._mapping_barrier = MappingBarrier()
        self._install_point_table(point_table)

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset(
            {
                ProtocolCapability.READ,
                ProtocolCapability.READ_MANY,
                ProtocolCapability.WRITE,
            }
        )

    def _compile_point_table(
        self, point_table: PointTable
    ) -> tuple[dict[str, ModbusPoint], frozenset[str], frozenset[str], str, str | None]:
        if point_table.protocol.name != "modbus":
            raise ConfigError("Modbus driver requires a Modbus point table")
        points = {
            point.point_id: parse_modbus_point(
                point,
                default_word_order=self._config.word_order,
                default_slave_id=self._config.slave_id,
            )
            for point in point_table.points.values()
        }
        configured = self._config.health_point_id
        if configured is not None and configured not in points:
            raise ConfigError(f"unknown Modbus health point: {configured}")
        readable = frozenset(
            point.point_id
            for point in point_table.points.values()
            if point.access in (PointAccess.READ, PointAccess.READ_WRITE)
        )
        writable = frozenset(
            point.point_id
            for point in point_table.points.values()
            if point.access in (PointAccess.WRITE, PointAccess.READ_WRITE)
        )
        writable_points = sorted(
            (points[point_id] for point_id in writable),
            key=lambda item: (item.slave_id, item.register_type, item.address),
        )
        for previous, current in pairwise(writable_points):
            if (
                previous.slave_id == current.slave_id
                and previous.register_type == current.register_type
                and current.address < previous.address + previous.count
            ):
                raise ConfigError(
                    f"overlapping Modbus writable points: "
                    f"{previous.point_id} and {current.point_id}"
                )
        if configured is not None and configured not in readable:
            raise ConfigError(f"Modbus health point '{configured}' is not readable")
        first_readable = next((key for key in points if key in readable), None)
        return points, readable, writable, point_table.point_table_id, configured or first_readable

    def _install_point_table(self, point_table: PointTable) -> None:
        points, readable, writable, table_id, health = self._compile_point_table(point_table)
        self._points = points
        self._readable = readable
        self._writable = writable
        self._point_table_id = table_id
        self._health_point_id = health
        self._point_table = point_table
        self._active_version = 1
        self._read_plan_cache.clear()

    async def update_point_table(
        self, point_table: PointTable, *, timeout: float
    ) -> PointTableUpdateResult:
        """在现有 Session 内验证改变的可读点；不写 PLC，也不重建连接。"""
        if not isinstance(point_table, PointTable):
            raise TypeError("point_table must be PointTable")
        if isinstance(timeout, bool) or not isinstance(timeout, int | float):
            raise ValueError("timeout must be a positive finite number")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be a positive finite number")

        def result(
            status: PointTableUpdateStatus,
            message: str,
            *,
            applied: bool = False,
            issues: tuple[PointTableIssue, ...] = (),
            unverified: tuple[str, ...] = (),
        ) -> PointTableUpdateResult:
            return PointTableUpdateResult(
                status=status,
                applied=applied,
                active_version=self._active_version,
                point_errors=issues,
                message=message,
                resource_state="READY" if self.is_open() else "FAULTED",
                unverified_points=unverified,
            )

        try:
            async with asyncio.timeout(timeout):
                async with self._mapping_barrier.write(), self._lifecycle:
                    if not self.is_open():
                        return result(
                            PointTableUpdateStatus.NOT_READY, "Modbus session is not ready"
                        )
                    if point_table == self._point_table:
                        return result(PointTableUpdateStatus.UNCHANGED, "point table unchanged")
                    try:
                        points, readable, writable, table_id, health = self._compile_point_table(
                            point_table
                        )
                    except (ConfigError, ValueError) as exc:
                        # Only attribute failures to a point if its individual
                        # Modbus mapping independently fails compilation.
                        # Whole-table/protocol failures must not invent IDs.
                        issues: list[PointTableIssue] = []
                        if point_table.protocol.name == "modbus":
                            for candidate in point_table.points.values():
                                try:
                                    parse_modbus_point(
                                        candidate,
                                        default_word_order=self._config.word_order,
                                        default_slave_id=self._config.slave_id,
                                    )
                                except (ConfigError, ValueError) as point_exc:
                                    issues.append(
                                        PointTableIssue(
                                            point_id=candidate.point_id,
                                            code=type(point_exc).__name__,
                                            message=str(point_exc),
                                            phase="validation",
                                        )
                                    )
                        return result(
                            PointTableUpdateStatus.VALIDATION_FAILED,
                            str(exc),
                            issues=tuple(issues),
                        )

                    changed = frozenset(
                        point_id
                        for point_id in self._points.keys() | points.keys()
                        if self._points.get(point_id) != points.get(point_id)
                        or (point_id in readable) != (point_id in self._readable)
                        or (point_id in writable) != (point_id in self._writable)
                    )
                    session = self._require_session()
                    newly_changed = changed & points.keys()
                    unverified = tuple(sorted(newly_changed - readable))
                    candidates = tuple(
                        points[point_id] for point_id in sorted(newly_changed & readable)
                    )
                    verification_groups = group_consecutive_reads(
                        candidates,
                        max_gap=self._config.read_merge_max_gap,
                    )
                    for group in verification_groups:
                        try:
                            await self._read_group(session, group)
                        except (ProtocolError, OSError, TimeoutError, ValueError) as exc:
                            return result(
                                PointTableUpdateStatus.VERIFICATION_FAILED,
                                f"Modbus online verification failed: {type(exc).__name__}",
                                issues=tuple(
                                    PointTableIssue(
                                        point_id=item.point_id,
                                        code=type(exc).__name__,
                                        message="grouped online read not confirmed",
                                        phase="verification",
                                    )
                                    for item in group
                                ),
                                unverified=unverified,
                            )

                    self._points = points
                    self._readable = readable
                    self._writable = writable
                    self._point_table_id = table_id
                    self._health_point_id = health
                    self._point_table = point_table
                    self._active_version += 1
                    for key in tuple(self._read_plan_cache):
                        if any(point_id in changed for point_id in key):
                            del self._read_plan_cache[key]
                    return result(
                        PointTableUpdateStatus.SUCCESS,
                        "point table applied",
                        applied=True,
                        unverified=unverified,
                    )
        except TimeoutError:
            return result(PointTableUpdateStatus.TIMEOUT, "Modbus update deadline expired")

    def _new_session(self) -> _ModbusSession | PollSession:
        return _ModbusSession(self._config)

    async def connect(self) -> None:
        async with self._mapping_barrier.write(), self._lifecycle:
            if self.is_open():
                return
            previous = self._session
            if previous is not None:
                await previous.close()
                self._session = None
            session = self._new_session()
            self._session = session
            await session.open(for_control=bool(self._writable))

    async def close(self) -> None:
        async with self._mapping_barrier.write(), self._lifecycle:
            session = self._session
            if session is None:
                return
            await session.close()
            self._session = None

    def is_open(self) -> bool:
        session = self._session
        return session is not None and session.is_open()

    def _require_session(self) -> _ModbusSession | PollSession:
        session = self._session
        if session is None or not session.is_open():
            raise ProtocolConnectionError("Modbus TCP connection is not available")
        return session

    def _point(self, point_id: str) -> ModbusPoint:
        point = self._points.get(point_id)
        if point is None:
            raise ConfigError(f"point '{point_id}' not in Modbus table '{self._point_table_id}'")
        return point

    async def health(self) -> ConnectionHealth:
        if not self.is_open():
            return ConnectionHealth(healthy=False, message="Modbus disconnected")
        if self._health_point_id is None:
            return ConnectionHealth(healthy=False, message="no Modbus health point")
        try:
            sample = await self.read_one(self._health_point_id)
        except ProtocolConnectionError as exc:
            return ConnectionHealth(healthy=False, message=str(exc))
        except ProtocolError as exc:
            return ConnectionHealth(
                healthy=False,
                message=f"Modbus health point failed: {exc}",
            )
        return ConnectionHealth(
            healthy=True,
            message=f"Modbus probe quality={sample.qualities[0]}",
        )

    async def _read_group(
        self,
        session: _ModbusSession | PollSession,
        group: Sequence[ModbusPoint],
    ) -> list[tuple[Sequence[ModbusPoint], Sequence[object], datetime]]:
        """Retry only a rejected gapped read as contiguous requests.

        A Modbus exception response can mean that the server rejects an
        unconfigured address within a merged span. Keep the fast single
        request for devices supporting gap reads; never turn transport
        failures into additional PLC requests.
        """
        first = group[0]
        start = first.address
        count = max(point.address + point.count for point in group) - start
        try:
            raw = await session.read(first.register_type, start, count, first.slave_id)
        except _ModbusIllegalDataAddressError:
            contiguous = group_consecutive_reads(group, max_gap=0)
            if len(contiguous) == 1:
                raise
            results: list[tuple[Sequence[ModbusPoint], Sequence[object], datetime]] = []
            for subgroup in contiguous:
                point = subgroup[0]
                sub_start = point.address
                sub_count = max(item.address + item.count for item in subgroup) - sub_start
                sub_raw = await session.read(
                    point.register_type, sub_start, sub_count, point.slave_id
                )
                results.append((subgroup, sub_raw, datetime.now(UTC)))
            return results
        return [(group, raw, datetime.now(UTC))]

    async def read_one(self, point_id: str) -> SampleColumns:
        async with self._mapping_barrier.read():
            point = self._point(point_id)
            if point_id not in self._readable:
                raise ConfigError(f"Modbus point '{point_id}' is not readable")
            session = self._require_session()
            raw = await session.read(
                point.register_type, point.address, point.count, point.slave_id
            )
            columns = SampleColumns((point_id,))
            _fill_group(columns, (point,), raw, datetime.now(UTC))
            return columns

    async def read_many(self, point_ids: Sequence[str]) -> Sequence[ProtocolSample]:
        if not point_ids:
            return ()
        requested = tuple(point_ids)
        columns = SampleColumns(tuple(dict.fromkeys(requested)))
        await self.read_columns(columns)
        return DiagnosticRows(columns, requested)

    async def read_columns(self, columns: SampleColumns) -> None:
        """批量结果填入本次读取独占的工作区。"""
        columns.reset()
        point_ids = columns.ids
        async with self._mapping_barrier.read():
            key = tuple(point_ids)
            groups = self._read_plan_cache.get(key)
            if groups is None:
                points = tuple(self._point(point_id) for point_id in key)
                if any(point.point_id not in self._readable for point in points):
                    raise ConfigError("Modbus read_many contains a write-only point")
            session = self._require_session()
            if groups is None:
                # 同一测点只执行一次物理读取，结果仍按请求序列恢复重复位置。
                unique_points = tuple(dict.fromkeys(points))
                groups = tuple(
                    tuple(group)
                    for group in group_consecutive_reads(
                        unique_points, max_gap=self._config.read_merge_max_gap
                    )
                )
                if self._config.read_plan_cache_size > 0:
                    self._read_plan_cache[key] = groups
                    if len(self._read_plan_cache) > self._config.read_plan_cache_size:
                        self._read_plan_cache.popitem(last=False)
            else:
                self._read_plan_cache.move_to_end(key)
            # 映射或读权限变更时，update_point_table 已在写屏障内清除相关计划。
            if self._block_owner is not groups:
                self._blocks = tuple(_compile_block(group, columns.positions) for group in groups)
                self._block_owner = groups
            blocks = self._blocks
            safe_groups: list[tuple[ModbusPoint, ...]] = []
            try:
                for group, block in zip(groups, blocks, strict=True):
                    started = time.monotonic_ns()
                    if block is not None and isinstance(session, PollSession):
                        # 编译时已验证无空洞、网络字序、连续列序。异址异常无需拆分重读。
                        first = group[0]
                        data = await session.read_payload(
                            first.register_type, first.address, 2 * len(group), first.slave_id
                        )
                        _fill_block(columns, block, data, datetime.now(UTC), len(group))
                        safe_groups.append(group)
                        continue
                    responses = await self._read_group(session, group)
                    received = time.monotonic_ns()
                    for subgroup, raw, received_at in responses:
                        safe_groups.append(tuple(subgroup))
                        _fill_group(
                            columns,
                            subgroup,
                            raw,
                            received_at,
                            block if subgroup is group else None,
                        )
                    logging.getLogger(__name__).debug(
                        "Modbus read slave=%d first=%d points=%d groups=%d io_ns=%d decode_ns=%d",
                        group[0].slave_id,
                        group[0].address,
                        len(group),
                        len(responses),
                        received - started,
                        time.monotonic_ns() - received,
                    )
            except _ModbusIllegalDataAddressError:
                # Never retain a merged span already rejected by the server.
                # A contiguous fallback may fail on an individually invalid
                # point; it must not return the samples read before failure.
                self._read_plan_cache.pop(key, None)
                if self._config.read_plan_cache_size > 0:
                    contiguous = tuple(
                        tuple(group)
                        for group in group_consecutive_reads(
                            tuple(self._point(name) for name in dict.fromkeys(key)), max_gap=0
                        )
                    )
                    # Persist the safe plan even when this call already used it.
                    # Otherwise the next failed cycle would evict it and the
                    # following cycle would recreate the rejected merged span.
                    self._read_plan_cache[key] = contiguous
                    self._read_plan_cache.move_to_end(key)
                raise
            # Remember an accepted contiguous plan after an IllegalDataAddress
            # response; do not trigger the same invalid merged read every cycle.
            if len(safe_groups) > len(groups) and key in self._read_plan_cache:
                self._read_plan_cache[key] = tuple(safe_groups)

    async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
        async with self._mapping_barrier.read():
            """编码单个测点并执行一次 Modbus 写事务。"""
            point = self._point(write.point)
            if point.point_id not in self._writable:
                return _result(point.point_id, WriteOutcome.CONFIRMED_FAILURE, "point not writable")
            try:
                if point.register_type in _READ_ONLY:
                    raise ValueError(f"{point.register_type} is read-only")
                if point.register_type == "coil":
                    values: tuple[int | bool, ...] = (_encode_coil(write.value, point.data_type),)
                else:
                    values = tuple(
                        _encode_registers(write.value, point.data_type, point.word_order)
                    )
                if len(values) != point.count:
                    raise ValueError("write encoder length does not match point span")
            except (TypeError, ValueError, struct.error) as exc:
                return _result(point.point_id, WriteOutcome.CONFIRMED_FAILURE, str(exc))

            try:
                session = self._require_session()
            except ProtocolConnectionError as exc:
                return _result(point.point_id, WriteOutcome.CONFIRMED_FAILURE, str(exc))
            with observe_dispatch() as evidence:
                outcome, message = await session.write(
                    point.register_type, point.address, values, point.slave_id
                )
            return ProtocolWriteResult(
                point.point_id,
                outcome,
                message,
                evidence.started if outcome is WriteOutcome.CONFIRMED_SUCCESS else None,
            )

    async def write_many(self, writes: Sequence[ProtocolWrite]) -> tuple[ProtocolWriteResult, ...]:
        """不支持多逻辑测点批量写入；单测点可使用 FC16。"""
        raise ProtocolCapabilityError("Modbus adapter does not support write_many")

    def subscribe(
        self,
        point_ids: Sequence[str],
        callback: ProtocolSampleCallback,
        *,
        interval: float | None = None,
    ) -> SubscriptionHandle:
        raise ProtocolCapabilityError("Modbus TCP has no remote subscription")

    async def listen(
        self,
        point_ids: Sequence[str],
        callback: ProtocolSampleCallback,
        *,
        interval: float | None = None,
    ) -> ListenHandle:
        raise ProtocolCapabilityError("Modbus TCP has no unsolicited listen")

    async def interrogate(self, request: InterrogationRequest) -> Sequence[ProtocolSample]:
        raise ProtocolCapabilityError("Modbus TCP has no interrogation")


_FORMATS = {
    key: struct.Struct(">" + code)
    for key, code in {
        "int16": "h",
        "uint16": "H",
        "int32": "i",
        "uint32": "I",
        "int64": "q",
        "uint64": "Q",
        "float32": "f",
        "float64": "d",
    }.items()
}


def _fill_block(
    columns: SampleColumns, block: _FloatBlock, data: bytes, stamp: datetime, n: int
) -> None:
    span = block.span
    columns.values[span] = block.values.unpack(data)
    columns.qualities[span] = block.qualities
    columns.source[span] = columns.received[span] = [stamp] * n
    columns.raw[span] = [data] * n
    columns.starts[span] = block.offsets
    columns.sizes[span] = block.sizes
    columns.count += n


def _fill_group(
    columns: SampleColumns,
    group: Sequence[ModbusPoint],
    raw: Sequence[object],
    stamp: datetime,
    block: _FloatBlock | None = None,
) -> None:
    """按响应块保留线序原文，低字在前时只交换字序，不交换字内字节。"""
    base = group[0].address
    if group[0].register_type in ("coil", "discrete_input"):
        bits = raw.payload if isinstance(raw, _BitRead) else None
        for point in group:
            offset = point.address - base
            bit = raw[offset] if offset < len(raw) else None
            valid = type(bit) in (bool, int) and bit in (0, 1)
            columns.put(
                point.point_id,
                bool(bit) if valid else None,
                Quality.GOOD if valid else Quality.BAD,
                stamp,
                stamp,
                bits,
                offset // 8,
                1 if bits else 0,
            )
        return
    if not all(type(word) is int and 0 <= word <= 65535 for word in raw):
        # 非法寄存器只污染所在点，仍保留其他点的线序字节。
        for point in group:
            offset = point.address - base
            words = raw[offset : offset + point.count]
            if len(words) != point.count or not all(
                type(w) is int and 0 <= w <= 65535 for w in words
            ):
                columns.put(point.point_id, None, Quality.BAD, stamp, stamp)
            else:
                _fill_group(columns, (point,), words, stamp)
        return
    if block is not None and len(raw) == 2 * len(group):
        data = block.words.pack(*raw)
        _fill_block(columns, block, data, stamp, len(group))
        return
    data = struct.pack(f">{len(raw)}H", *raw)
    reversed_words = None
    for point in group:
        start = (point.address - base) * 2
        size = point.count * 2
        if start + size > len(data):
            columns.put(point.point_id, None, Quality.BAD, stamp, stamp)
            continue
        buf = data
        pos = start
        if size > 2 and point.word_order == "little_endian":
            if reversed_words is None:
                reversed_words = struct.pack(f">{len(raw)}H", *reversed(raw))
            buf = reversed_words
            pos = len(data) - start - size
        decoder = _FORMATS.get(point.data_type)
        if decoder is None or decoder.size != size:
            columns.put(point.point_id, None, Quality.BAD, stamp, stamp, data, start, size)
        else:
            columns.put(
                point.point_id,
                decoder.unpack_from(buf, pos)[0],
                Quality.GOOD,
                stamp,
                stamp,
                data,
                start,
                size,
            )


def _result(
    point_id: str, outcome: WriteOutcome, message: str | None = None
) -> ProtocolWriteResult:
    return ProtocolWriteResult(point_id=point_id, outcome=outcome, message=message)


class PollModbusDriver(ModbusDriver):
    """采集端不创建控制会话。"""

    def _new_session(self) -> PollSession:
        return PollSession(self._config)

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset({ProtocolCapability.READ, ProtocolCapability.READ_MANY})
