"""Modbus TCP ProtocolPort；组织测点读写，协议事务交由 Session。"""

from __future__ import annotations

import asyncio
import logging
import math
import struct
import time
from collections import OrderedDict
from collections.abc import Sequence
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
from core.domain import ConnectionEndpoint, PointAccess, PointTable, ProtocolOptions
from core.infrastructure.protocol.dispatch import observe_dispatch
from core.infrastructure.protocol.mapping_barrier import MappingBarrier

from .codec import _encode_coil, _encode_registers, decode
from .config import parse_modbus_config
from .mapping import ModbusPoint, group_consecutive_reads, parse_modbus_point
from .session import _BitRead, _ModbusIllegalDataAddressError, _ModbusSession

_READ_ONLY = frozenset({"discrete_input", "input"})


class ModbusDriver:
    """一个 endpoint 对应一个当前 Session；不持有第三方请求锁。"""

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
        self._session: _ModbusSession | None = None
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
                async with self._mapping_barrier.write():
                    async with self._lifecycle:
                        if not self.is_open():
                            return result(
                                PointTableUpdateStatus.NOT_READY, "Modbus session is not ready"
                            )
                        if point_table == self._point_table:
                            return result(PointTableUpdateStatus.UNCHANGED, "point table unchanged")
                        try:
                            points, readable, writable, table_id, health = (
                                self._compile_point_table(point_table)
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

    async def connect(self) -> None:
        async with self._mapping_barrier.write(), self._lifecycle:
            if self.is_open():
                return
            previous = self._session
            if previous is not None:
                await previous.close()
                self._session = None
            session = _ModbusSession(self._config)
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

    def _require_session(self) -> _ModbusSession:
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
            message=f"Modbus probe quality={sample.quality.value}",
        )

    async def _read_group(
        self, session: _ModbusSession, group: Sequence[ModbusPoint]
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

    async def read_one(self, point_id: str) -> ProtocolSample:
        async with self._mapping_barrier.read():
            point = self._point(point_id)
            if point_id not in self._readable:
                raise ConfigError(f"Modbus point '{point_id}' is not readable")
            session = self._require_session()
            raw = await session.read(
                point.register_type, point.address, point.count, point.slave_id
            )
            return _sample(point, raw)

    async def read_many(self, point_ids: Sequence[str]) -> tuple[ProtocolSample, ...]:
        async with self._mapping_barrier.read():
            if not point_ids:
                return ()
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
            samples: dict[str, ProtocolSample] = {}
            safe_groups: list[tuple[ModbusPoint, ...]] = []
            try:
                for group in groups:
                    started = time.monotonic_ns()
                    responses = await self._read_group(session, group)
                    received = time.monotonic_ns()
                    for subgroup, raw, received_at in responses:
                        safe_groups.append(tuple(subgroup))
                        start = subgroup[0].address
                        for point in subgroup:
                            offset = point.address - start
                            samples[point.point_id] = _sample(
                                point, raw, received_at, offset=offset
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
            return tuple(samples[name] for name in key)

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

    async def interrogate(self, request: InterrogationRequest) -> tuple[ProtocolSample, ...]:
        raise ProtocolCapabilityError("Modbus TCP has no interrogation")


def _sample(
    point: ModbusPoint,
    raw: Sequence[object],
    received_at: datetime | None = None,
    *,
    offset: int = 0,
) -> ProtocolSample:
    """统一将单个测点原始数据解码为带质量和本地时标的协议样本。"""
    now = received_at or datetime.now(UTC)
    # FC03/04 register words are the actual received data field in wire order.
    # 位点取当前响应中实际承载该点的八位组，保留相邻位和填充位。
    payload = raw.payload[offset // 8 : offset // 8 + 1] if isinstance(raw, _BitRead) else None
    raw = raw[offset : offset + point.count]
    if (
        point.register_type in ("holding", "input")
        and len(raw) == point.count
        and all(
            isinstance(word, int) and not isinstance(word, bool) and 0 <= word <= 65535
            for word in raw
        )
    ):
        words = [word for word in raw if isinstance(word, int)]
        payload = struct.pack(f">{len(words)}H", *words)
    try:
        value = decode(point, raw)
        quality = Quality.GOOD
    except (IndexError, TypeError, ValueError, struct.error):
        value = None
        quality = Quality.BAD
    return ProtocolSample(
        point_id=point.point_id,
        value=value,
        quality=quality,
        timestamp=now,
        receive_time=now,
        raw_payload=payload,
    )


def _result(
    point_id: str, outcome: WriteOutcome, message: str | None = None
) -> ProtocolWriteResult:
    return ProtocolWriteResult(point_id=point_id, outcome=outcome, message=message)
