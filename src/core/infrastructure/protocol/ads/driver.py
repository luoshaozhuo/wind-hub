"""单 PLC ADS 协议驱动：连接策略、读写、订阅与安全关闭。"""

from __future__ import annotations

import asyncio
import math
import struct
import sys
from collections.abc import Sequence
from ctypes import Structure, c_uint32
from datetime import UTC, datetime
from typing import Any, Literal

import pyads  # type: ignore[import-untyped]
from pyads.constants import ADSIGRP_SUMUP_READ, ADSIGRP_SUMUP_WRITE  # type: ignore[import-untyped]

from core.application.errors import ConfigError, ProtocolCapabilityError, ProtocolError
from core.application.port.protocol import (
    ListenHandle,
    ProtocolSampleCallback,
)
from core.application.protocol_contract import (
    ConnectionHealth,
    InterrogationRequest,
    PointTableIssue,
    PointTableUpdateResult,
    PointTableUpdateStatus,
    ProtocolCapability,
    ProtocolLifecycleState,
    ProtocolSample,
    ProtocolWrite,
    ProtocolWriteResult,
    Quality,
    WriteOutcome,
)
from core.application.sample_columns import DiagnosticRows, SampleColumns
from core.application.settings import ADSLocalConfig
from core.domain import ConnectionEndpoint, PointAccess, PointTable, ProtocolOptions
from core.infrastructure.protocol.dispatch import observe_dispatch
from core.infrastructure.protocol.mapping_barrier import MappingBarrier

from .codec import (
    _coerce_write_value,
    _decode_sum_write_errors,
    _encode_value,
    encode_sum_write,
)
from .config import ADSConfig, parse_ads_config
from .mapping import ADSPoint, parse_ads_point, symbol_index_address
from .session import ADSCommandNotSentError, _AdsSession
from .subscription import ADSSubscription


class _SumReadItem(Structure):
    _fields_ = [("iGroup", c_uint32), ("iOffset", c_uint32), ("size", c_uint32)]


_LOCAL_IDENTITY: ADSLocalConfig | None = None
_LOCAL_PORT_OPEN = False
_LOCAL_CLOSED = False
_LOCAL_LOCK = asyncio.Lock()
_REMOTE_ROUTE_LOCK = asyncio.Lock()
_ROUTE_TASKS: set[asyncio.Task[bool]] = set()
_ACTIVE_SESSIONS: set[_AdsSession] = set()


class ADSDriver:
    """仅有一个活动 Session 的 ADS ProtocolPort 实现。"""

    def __init__(
        self,
        endpoint: ConnectionEndpoint,
        point_table: PointTable,
        protocol_options: ProtocolOptions,
    ) -> None:
        self._config: ADSConfig = parse_ads_config(endpoint, protocol_options)
        if point_table.protocol.name != "ads":
            raise ConfigError("ADS driver requires an ADS point table")
        if not self._config.target_net_id:
            raise ConfigError("ADS target_net_id is required")
        self._state = ProtocolLifecycleState.DISCONNECTED
        self._lifecycle = asyncio.Lock()
        self._mapping_barrier = MappingBarrier()
        self._session: _AdsSession | None = None
        self._subscriptions: set[ADSSubscription] = set()
        self._pending_table_updates = 0
        self._configured_points: dict[str, ADSPoint] = {}
        self._points: dict[str, ADSPoint] = {}
        self._sum_owner: dict[str, ADSPoint] | None = None
        self._sum_ids: tuple[str, ...] = ()
        self._sum_plan: list[tuple[tuple[ADSPoint, ...], Any, int, struct.Struct | None, int]] = []
        self._readable: frozenset[str] = frozenset()
        self._writable: frozenset[str] = frozenset()
        self._install_point_table(point_table)
        self._point_table = point_table
        self._active_version: int | None = None

    @classmethod
    async def initialize_local(cls, config: ADSLocalConfig) -> None:
        global _LOCAL_IDENTITY, _LOCAL_PORT_OPEN, _LOCAL_CLOSED
        async with _LOCAL_LOCK:
            if _LOCAL_IDENTITY is not None:
                if config != _LOCAL_IDENTITY:
                    raise ConfigError("ADS local AMS identity mismatch")
                return
            if sys.platform.startswith("linux"):
                await asyncio.to_thread(pyads.open_port)
                _LOCAL_PORT_OPEN = True
                try:
                    await asyncio.to_thread(pyads.set_local_address, config.local_ams_net_id)
                except BaseException:
                    await asyncio.to_thread(pyads.close_port)
                    _LOCAL_PORT_OPEN = False
                    raise
            _LOCAL_IDENTITY = config
            _LOCAL_CLOSED = False

    @classmethod
    async def close_local(cls) -> None:
        global _LOCAL_IDENTITY, _LOCAL_PORT_OPEN, _LOCAL_CLOSED
        async with _LOCAL_LOCK:
            if _ACTIVE_SESSIONS or _ROUTE_TASKS:
                raise ProtocolError("ADS sessions or route operations still own AMS resources")
            if _LOCAL_PORT_OPEN:
                await asyncio.to_thread(pyads.close_port)
                _LOCAL_PORT_OPEN = False
            _LOCAL_IDENTITY = None
            _LOCAL_CLOSED = True

    @property
    def state(self) -> ProtocolLifecycleState:
        return self._state

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset(
            {
                ProtocolCapability.READ,
                ProtocolCapability.READ_MANY,
                ProtocolCapability.WRITE,
                ProtocolCapability.WRITE_MANY,
                ProtocolCapability.SUBSCRIBE,
            }
        )

    def _install_point_table(self, point_table: PointTable) -> None:
        if point_table.protocol.name != "ads":
            raise ConfigError("ADS point table protocol mismatch")
        mapped = {point.point_id: parse_ads_point(point) for point in point_table.points.values()}
        self._configured_points = mapped
        self._points = mapped
        self._readable = frozenset(
            point.point_id
            for point in point_table.points.values()
            if point.access in (PointAccess.READ, PointAccess.READ_WRITE)
        )
        self._writable = frozenset(
            point.point_id
            for point in point_table.points.values()
            if point.access in (PointAccess.WRITE, PointAccess.READ_WRITE)
        )

    async def update_point_table(
        self, point_table: PointTable, *, timeout: float
    ) -> PointTableUpdateResult:
        self._pending_table_updates += 1
        try:
            return await self._update_point_table(point_table, timeout=timeout)
        finally:
            self._pending_table_updates -= 1

    async def _update_point_table(
        self, point_table: PointTable, *, timeout: float
    ) -> PointTableUpdateResult:
        """保持当前 ADS Session，增量核对 Symbol 后提交整份映射。"""
        if not isinstance(point_table, PointTable):
            raise TypeError("point_table must be PointTable")
        if isinstance(timeout, bool) or not isinstance(timeout, int | float):
            raise ValueError("timeout must be a positive finite number")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be a positive finite number")

        applied = False
        state: Literal["READY", "DEGRADED", "FAULTED"] = "READY"
        unverified: tuple[str, ...] = ()
        residual: tuple[str, ...] = ()

        def result(
            status: PointTableUpdateStatus,
            message: str,
            *,
            errors: tuple[PointTableIssue, ...] = (),
        ) -> PointTableUpdateResult:
            return PointTableUpdateResult(
                status=status,
                applied=applied,
                active_version=self._active_version,
                point_errors=errors,
                message=message,
                resource_state=state if state != "READY" or self.is_open() else "FAULTED",
                unverified_points=unverified,
                residual_resources=residual,
            )

        try:
            async with asyncio.timeout(timeout):
                async with self._mapping_barrier.write():
                    async with self._lifecycle:
                        if not self.is_open() or self._session is None:
                            return result(
                                PointTableUpdateStatus.NOT_READY, "ADS session is not ready"
                            )
                        if point_table == self._point_table:
                            return result(PointTableUpdateStatus.UNCHANGED, "point table unchanged")
                        if point_table.protocol.name != "ads":
                            return result(
                                PointTableUpdateStatus.VALIDATION_FAILED,
                                "ADS point table protocol mismatch",
                            )
                        try:
                            configured = {
                                point.point_id: parse_ads_point(point)
                                for point in point_table.points.values()
                            }
                        except (ConfigError, ValueError) as exc:
                            return result(PointTableUpdateStatus.VALIDATION_FAILED, str(exc))

                        next_readable = frozenset(
                            item.point_id
                            for item in point_table.points.values()
                            if item.access in (PointAccess.READ, PointAccess.READ_WRITE)
                        )
                        next_writable = frozenset(
                            item.point_id
                            for item in point_table.points.values()
                            if item.access in (PointAccess.WRITE, PointAccess.READ_WRITE)
                        )
                        changed = frozenset(
                            point_id
                            for point_id in self._configured_points.keys() | configured.keys()
                            if (
                                self._configured_points.get(point_id) != configured.get(point_id)
                                or (point_id in self._readable) != (point_id in next_readable)
                                or (point_id in self._writable) != (point_id in next_writable)
                            )
                        )
                        unverified = tuple(
                            sorted(
                                point_id
                                for point_id in changed & configured.keys()
                                if point_table.points[point_id].access is PointAccess.WRITE
                            )
                        )
                        resolved = {
                            point_id: self._points[point_id]
                            for point_id in configured.keys() - changed
                        }
                        session = self._session
                        try:
                            for point_id in sorted(changed & configured.keys()):
                                point = configured[point_id]
                                info = await session.execute(
                                    operation="get_symbol", name=point.symbol
                                )
                                group, offset = symbol_index_address(point.symbol, info)
                                if point.address_resolved and (point.group, point.offset) != (
                                    group,
                                    offset,
                                ):
                                    raise ConfigError("ADS configured symbol address mismatch")
                                resolved[point_id] = point.resolved(
                                    index_group=group, index_offset=offset
                                )
                        except Exception as exc:
                            return result(
                                PointTableUpdateStatus.VERIFICATION_FAILED,
                                "ADS symbol verification failed",
                                errors=(
                                    PointTableIssue(
                                        point_id=point_id,
                                        code=type(exc).__name__,
                                        message="symbol resolution or address verification failed",
                                        phase="verification",
                                    ),
                                ),
                            )

                        affected = [
                            subscription
                            for subscription in tuple(self._subscriptions)
                            if subscription.point_ids & changed
                        ]
                        prepared = []
                        try:
                            for subscription in affected:
                                selected = tuple(
                                    resolved[point_id]
                                    for point_id in sorted(
                                        subscription.point_ids & resolved.keys() & next_readable
                                    )
                                )
                                prepared.append(
                                    (subscription, await subscription.prepare_update(selected))
                                )
                        except Exception as exc:
                            leftovers: list[str] = []
                            for subscription, candidate in prepared:
                                leftovers.extend(await subscription.abandon_prepared(candidate))
                            uncertain = tuple(
                                f"ADS subscription:{index}:registration-unconfirmed"
                                for index, subscription in enumerate(affected)
                                if subscription._registration_uncertain
                            )
                            if (
                                leftovers
                                or uncertain
                                or any(subscription._retired_handles for subscription in affected)
                            ):
                                self._state = ProtocolLifecycleState.FAULTED
                                state = "FAULTED"
                                residual = (*leftovers, *uncertain)
                            return result(
                                PointTableUpdateStatus.APPLY_FAILED,
                                f"ADS candidate preparation failed: {type(exc).__name__}",
                            )

                        # 新代次只在全部候选句柄准备好之后同步激活。
                        locked: list[ADSSubscription] = []
                        try:
                            for subscription, _ in prepared:
                                await subscription.delivery_lock.acquire()
                                locked.append(subscription)
                            self._configured_points = configured
                            self._points = resolved
                            self._readable = next_readable
                            self._writable = next_writable
                            self._point_table = point_table
                            self._active_version = (self._active_version or 0) + 1
                            applied = True
                            for subscription, candidate in prepared:
                                subscription.commit_update(candidate)
                        finally:
                            for subscription in reversed(locked):
                                subscription.delivery_lock.release()

                        leftovers = []
                        for subscription, _ in prepared:
                            leftovers.extend(await subscription.cleanup_retired())
                        if leftovers:
                            state = "FAULTED"
                            residual = tuple(leftovers)
                            self._state = ProtocolLifecycleState.FAULTED
                            return result(
                                PointTableUpdateStatus.APPLY_FAILED,
                                "ADS new map active but old Notification handles remain",
                            )
                        return result(PointTableUpdateStatus.SUCCESS, "ADS point table applied")
        except asyncio.CancelledError:
            # 外部取消不能证明 Native 注册/删除已经收敛；保留句柄所有权，
            # 必须先 close() 确认，再允许后续 connect()。
            if applied or any(
                (
                    subscription._retired_handles
                    or subscription._prepared_handles
                    or subscription._registration_uncertain
                )
                for subscription in self._subscriptions
            ):
                state = "FAULTED"
                self._state = ProtocolLifecycleState.FAULTED
            raise
        except TimeoutError:
            if applied:
                state = "FAULTED"
                self._state = ProtocolLifecycleState.FAULTED
            if any(
                (
                    subscription._retired_handles
                    or subscription._prepared_handles
                    or subscription._registration_uncertain
                )
                for subscription in self._subscriptions
            ):
                state = "FAULTED"
                self._state = ProtocolLifecycleState.FAULTED
                residual = tuple(
                    f"ADS subscription:{index}"
                    for index, subscription in enumerate(
                        sorted(self._subscriptions, key=lambda item: tuple(sorted(item.point_ids)))
                    )
                    if subscription._retired_handles
                    or subscription._prepared_handles
                    or subscription._registration_uncertain
                )
            return result(PointTableUpdateStatus.TIMEOUT, "ADS update deadline expired")

    async def connect(self) -> None:
        """Open the PLC and verify every configured point before becoming ready."""
        async with self._mapping_barrier.write(), self._lifecycle:
            if self._state is ProtocolLifecycleState.CONNECTED:
                return
            if self._state is not ProtocolLifecycleState.DISCONNECTED or _LOCAL_CLOSED:
                raise ProtocolError("ADS driver is not available for connect")

            self._state = ProtocolLifecycleState.CONNECTING
            try:
                for attempt in range(2 if self._config.route_auto_add else 1):
                    session = _AdsSession(
                        self._config.target_net_id,
                        self._config.target_port,
                        self._config.host,
                    )
                    self._session = session
                    _ACTIVE_SESSIONS.add(session)
                    try:
                        try:
                            await session.open()
                        except Exception as exc:
                            # Only an open failure may trigger route registration.
                            if attempt != 0 or not self._config.route_auto_add:
                                raise
                            await session.close()
                            _ACTIVE_SESSIONS.discard(session)
                            self._session = None
                            if _LOCAL_IDENTITY is None:
                                raise ConfigError(
                                    "ADS local AMS identity is not initialized"
                                ) from exc
                            async with _REMOTE_ROUTE_LOCK:
                                # shield keeps native route registration alive if the caller
                                # is cancelled. _ROUTE_TASKS then prevents close_local()
                                # from closing AMS resources before that thread finishes.
                                route_task = asyncio.create_task(
                                    asyncio.to_thread(
                                        pyads.add_route_to_plc,
                                        _LOCAL_IDENTITY.local_ams_net_id,
                                        _LOCAL_IDENTITY.local_ip,
                                        self._config.host,
                                        self._config.username,
                                        self._config.password,
                                    )
                                )
                                _ROUTE_TASKS.add(route_task)

                                def release_route(done: asyncio.Task[bool]) -> None:
                                    _ROUTE_TASKS.discard(done)
                                    if not done.cancelled():
                                        done.exception()

                                route_task.add_done_callback(release_route)
                                if not await asyncio.shield(route_task):
                                    raise ProtocolError(
                                        "ADS automatic route registration failed"
                                    ) from exc
                            continue

                        timeout_ms = (
                            _LOCAL_IDENTITY.request_timeout_ms
                            if _LOCAL_IDENTITY is not None
                            else int(self._config.timeout * 1000)
                        )
                        # ms: 当前 ADS 请求的原生超时（毫秒），不限定整个 connect()。
                        await session.execute(operation="set_timeout", ms=timeout_ms)
                        # read_state 无参数：读取 PLC 的 ADS 状态与设备状态。
                        plc_state, _ = await session.execute(operation="read_state")
                        if plc_state != pyads.ADSSTATE_RUN:
                            raise ProtocolError("ADS PLC is not in RUN state")
                        points = await self._resolve_points(session)
                    except BaseException:
                        if self._session is session:
                            try:
                                # Session serializes close after any pending native I/O.
                                await session.close()
                            except BaseException:
                                self._state = ProtocolLifecycleState.FAULTED
                                raise
                            _ACTIVE_SESSIONS.discard(session)
                            self._session = None
                        raise
                    self._points = points
                    if self._active_version is None:
                        self._active_version = 1
                    self._state = ProtocolLifecycleState.CONNECTED
                    return
            except BaseException:
                if self._state is not ProtocolLifecycleState.FAULTED:
                    self._state = (
                        ProtocolLifecycleState.FAULTED
                        if self._session is not None
                        else ProtocolLifecycleState.DISCONNECTED
                    )
                raise

    async def _resolve_points(self, session: _AdsSession) -> dict[str, ADSPoint]:
        """Resolve and validate every configured symbol against this PLC session."""
        resolved: dict[str, ADSPoint] = {}
        for point_id, point in self._configured_points.items():
            try:
                # name: PLC Symbol 全名，用于查询实际 Index Group/Offset。
                info = await session.execute(operation="get_symbol", name=point.symbol)
                group, offset = symbol_index_address(point.symbol, info)
            except Exception as exc:
                raise ConfigError(
                    f"ADS point '{point_id}': cannot resolve symbol '{point.symbol}': {exc}"
                ) from exc

            if point.address_resolved and (point.group, point.offset) != (group, offset):
                raise ConfigError(
                    f"ADS point '{point_id}': configured group/offset "
                    f"({point.group}, {point.offset}) does not match symbol "
                    f"'{point.symbol}' ({group}, {offset})"
                )
            resolved[point_id] = point.resolved(index_group=group, index_offset=offset)
        return resolved

    async def close(self) -> None:
        """Stop subscriptions, then close the physical session under one lock."""
        async with self._mapping_barrier.write(), self._lifecycle:
            if self._state is ProtocolLifecycleState.DISCONNECTED:
                return
            self._state = ProtocolLifecycleState.CLOSING
            try:
                errors: list[Exception] = []
                for subscription in tuple(self._subscriptions):
                    try:
                        await subscription.stop()
                    except Exception as exc:
                        errors.append(exc)
                session = self._session
                if session is not None:
                    await session.close()
                    if not session.is_settled:
                        raise ProtocolError("ADS session close is not settled")
                    _ACTIVE_SESSIONS.discard(session)
                    self._session = None
                if errors:
                    raise ExceptionGroup("ADS subscriptions not fully released", errors)
                self._subscriptions.clear()
                self._state = ProtocolLifecycleState.DISCONNECTED
            except BaseException:
                self._state = ProtocolLifecycleState.FAULTED
                raise

    def is_open(self) -> bool:
        return (
            self._state is ProtocolLifecycleState.CONNECTED
            and self._session is not None
            and self._session.is_open
        )

    async def health(self) -> ConnectionHealth:
        if not self.is_open():
            return ConnectionHealth(False, self._state.value)
        try:
            session = self._require_session()
            # read_state 无参数：健康检查读取 PLC 状态。
            plc, _ = await session.execute(operation="read_state")
            return ConnectionHealth(plc == pyads.ADSSTATE_RUN, str(plc))
        except Exception as exc:
            return ConnectionHealth(False, str(exc))

    def _require_session(self) -> _AdsSession:
        if not self.is_open() or self._session is None:
            raise ProtocolError("ADS driver is not connected")
        return self._session

    def _mapped(self, ids: Sequence[str]) -> tuple[ADSPoint, ...]:
        try:
            return tuple(self._points[point_id] for point_id in ids)
        except KeyError as exc:
            raise ProtocolError(f"Unknown ADS point: {exc}") from exc

    async def read_one(self, point_id: str) -> SampleColumns:
        async with self._mapping_barrier.read():
            session = self._require_session()
            point = self._mapped((point_id,))[0]
            if point_id not in self._readable:
                raise ConfigError(f"ADS point '{point_id}' is not readable")
            # index_group/index_offset: PLC 点地址；plc_datatype: 读取字节数。
            raw = await session.execute(
                operation="read",
                index_group=point.group,
                index_offset=point.offset,
                plc_datatype=pyads.PLCTYPE_BYTE * point.size,
                return_ctypes=False,
                check_length=True,
            )
            received_at = datetime.now(UTC)
            payload: bytes | None = None
            try:
                candidate = bytes(raw)
                if len(candidate) != point.size:
                    raise ValueError("ADS point response length mismatch")
                payload = candidate
                value = point.decoder(payload, 0)
                quality = Quality.GOOD
            except (ValueError, TypeError, UnicodeDecodeError, struct.error):
                value = None
                quality = Quality.BAD
            columns = SampleColumns((point_id,))
            columns.put(
                point_id, value, quality, received_at, received_at, payload, 0, len(payload or b"")
            )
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
            session = self._require_session()
            key = tuple(point_ids)
            if self._sum_owner is not self._points or key != self._sum_ids:
                mapped = self._mapped(key)
                if any(point_id not in self._readable for point_id in key):
                    raise ConfigError("ADS read_many contains a write-only point")
                plan = []
                limit = self._config.max_subs_per_sum
                for start in range(0, len(mapped), limit):
                    chunk = mapped[start : start + limit]
                    request = (_SumReadItem * len(chunk))(
                        *(_SumReadItem(p.group, p.offset, p.size) for p in chunk)
                    )
                    # 只有整块 REAL 且冻结列序一致才允许连续写入。
                    bulk = (
                        struct.Struct(f"<{len(chunk)}f")
                        if all(
                            p.data_type == "REAL"
                            and p.size == 4
                            and columns.positions[p.point_id] == start + i
                            for i, p in enumerate(chunk)
                        )
                        else None
                    )
                    plan.append(
                        (chunk, request, 4 * len(chunk) + sum(p.size for p in chunk), bulk, start)
                    )
                self._sum_owner, self._sum_ids, self._sum_plan = self._points, key, plan
            else:
                plan = self._sum_plan
            for chunk, request, expected, bulk, start in plan:
                reply = await session.execute(
                    operation="read_write",
                    index_group=ADSIGRP_SUMUP_READ,
                    index_offset=len(chunk),
                    plc_read_datatype=pyads.PLCTYPE_BYTE * expected,
                    value=request,
                    plc_write_datatype=_SumReadItem * len(chunk),
                    return_ctypes=False,
                    check_length=True,
                )
                raw = bytes(reply)
                if len(raw) != expected:
                    raise ProtocolError("ADS Sum Read response length mismatch")
                errors = struct.unpack_from(f"<{len(chunk)}I", raw)
                offset = 4 * len(chunk)
                if bulk is not None and not any(errors):
                    count = len(chunk)
                    span = slice(start, start + count)
                    columns.values[span] = bulk.unpack_from(raw, offset)
                    columns.qualities[span] = ["good"] * count
                    columns.raw[span] = [raw] * count
                    columns.starts[span] = range(offset, expected, 4)
                    columns.sizes[span] = [4] * count
                    continue
                for point, error in zip(chunk, errors, strict=True):
                    scalar = None
                    quality = Quality.BAD
                    if not error:
                        try:
                            scalar = point.decoder(raw, offset)
                            quality = Quality.GOOD
                        except (ValueError, TypeError, UnicodeDecodeError, struct.error):
                            quality = Quality.BAD
                    i = columns.positions[point.point_id]
                    columns.values[i] = scalar
                    columns.qualities[i] = quality.value
                    if not error:
                        columns.raw[i] = raw
                        columns.starts[i] = offset
                        columns.sizes[i] = point.size
                    offset += point.size
            received_at = datetime.now(UTC)
            columns.count = len(key)
            columns.source[:] = columns.received[:] = [received_at] * len(key)

    async def write_one(self, write: ProtocolWrite[Any]) -> ProtocolWriteResult:
        async with self._mapping_barrier.read():
            session = self._require_session()
            point = self._mapped((write.point,))[0]
            if write.point not in self._writable:
                return ProtocolWriteResult(
                    write.point,
                    WriteOutcome.CONFIRMED_FAILURE,
                    "ADS point is not writable",
                )
            try:
                value = _coerce_write_value(write.value, point.data_type)
                raw = _encode_value(value, point)
            except (TypeError, ValueError, ConfigError, OverflowError) as exc:
                return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_FAILURE, str(exc))
            try:
                # index_group/index_offset: PLC 点地址；value/plc_datatype: 写入字节及类型。
                with observe_dispatch() as evidence:
                    await session.execute(
                        operation="write",
                        index_group=point.group,
                        index_offset=point.offset,
                        value=(pyads.PLCTYPE_BYTE * len(raw)).from_buffer_copy(raw),
                        plc_datatype=pyads.PLCTYPE_BYTE * len(raw),
                    )
            except ADSCommandNotSentError as exc:
                return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_FAILURE, str(exc))
            except Exception as exc:
                return ProtocolWriteResult(write.point, WriteOutcome.UNKNOWN, str(exc))
            return ProtocolWriteResult(
                write.point, WriteOutcome.CONFIRMED_SUCCESS, dispatched_at=evidence.started
            )

    async def write_many(
        self, writes: Sequence[ProtocolWrite[Any]]
    ) -> tuple[ProtocolWriteResult, ...]:
        async with self._mapping_barrier.read():
            if not writes:
                return ()
            session = self._require_session()
            mapped = self._mapped([item.point for item in writes])
            results: list[ProtocolWriteResult | None] = [None] * len(writes)
            prepared: list[tuple[int, ADSPoint, bytes]] = []
            for index, (write, point) in enumerate(zip(writes, mapped, strict=True)):
                if write.point not in self._writable:
                    results[index] = ProtocolWriteResult(
                        write.point,
                        WriteOutcome.CONFIRMED_FAILURE,
                        "ADS point is not writable",
                    )
                    continue
                try:
                    value = _coerce_write_value(write.value, point.data_type)
                    prepared.append((index, point, _encode_value(value, point)))
                except (TypeError, ValueError, ConfigError, OverflowError) as exc:
                    results[index] = ProtocolWriteResult(
                        write.point, WriteOutcome.CONFIRMED_FAILURE, str(exc)
                    )
            limit = self._config.max_subs_per_sum
            for start in range(0, len(prepared), limit):
                chunk = prepared[start : start + limit]
                try:
                    payload = encode_sum_write(chunk)
                    request_type = pyads.PLCTYPE_BYTE * len(payload)
                    # index_group: Sum Write 命令；index_offset: 子请求数。
                    # plc_read_datatype: 每点错误码；value/plc_write_datatype: 地址头和写入数据。
                    with observe_dispatch() as evidence:
                        reply = await session.execute(
                            operation="read_write",
                            index_group=ADSIGRP_SUMUP_WRITE,
                            index_offset=len(chunk),
                            plc_read_datatype=pyads.PLCTYPE_BYTE * (4 * len(chunk)),
                            value=request_type.from_buffer_copy(payload),
                            plc_write_datatype=request_type,
                            return_ctypes=False,
                            check_length=True,
                        )
                    errors = _decode_sum_write_errors(reply, len(chunk))
                except Exception as exc:
                    outcome = (
                        WriteOutcome.CONFIRMED_FAILURE
                        if isinstance(exc, ADSCommandNotSentError)
                        else WriteOutcome.UNKNOWN
                    )
                    for index, point, _ in chunk:
                        results[index] = ProtocolWriteResult(point.point_id, outcome, str(exc))
                    for index, point, _ in prepared[start + len(chunk) :]:
                        results[index] = ProtocolWriteResult(
                            point.point_id, WriteOutcome.CONFIRMED_FAILURE, "not sent"
                        )
                    break
                for (index, point, _), error in zip(chunk, errors, strict=True):
                    results[index] = ProtocolWriteResult(
                        point.point_id,
                        (
                            WriteOutcome.CONFIRMED_SUCCESS
                            if error == 0
                            else WriteOutcome.CONFIRMED_FAILURE
                        ),
                        None if error == 0 else f"ADS error {error}",
                        evidence.started,
                    )
            if any(result is None for result in results):
                raise ProtocolError("ADS write result incomplete")
            return tuple(result for result in results if result is not None)

    def subscribe(
        self,
        point_ids: Sequence[str],
        callback: ProtocolSampleCallback,
        *,
        interval: float | None = None,
    ) -> ADSSubscription:
        if self._pending_table_updates:
            raise ProtocolError("ADS subscription creation is blocked during point table update")
        session = self._require_session()
        selected = tuple(
            point_ids or (point_id for point_id in self._points if point_id in self._readable)
        )
        mapped = self._mapped(selected)
        if not mapped:
            raise ConfigError("ADS subscription requires configured readable points")
        if any(point_id not in self._readable for point_id in selected):
            raise ConfigError("ADS subscription contains a write-only point")
        subscription = ADSSubscription(
            session,
            mapped,
            callback,
            interval=self._config.notification_interval if interval is None else interval,
            trigger=self._config.notification_trigger,
            max_block_bytes=self._config.max_block_bytes,
            max_delay=self._config.max_delay,
            queue_capacity=self._config.notification_queue_capacity,
            barrier=self._mapping_barrier,
            on_stopped=self._subscriptions.discard,
        )
        self._subscriptions.add(subscription)
        return subscription

    async def listen(
        self,
        point_ids: Sequence[str],
        callback: ProtocolSampleCallback,
        *,
        interval: float | None = None,
    ) -> ListenHandle:
        del point_ids, callback, interval
        raise ProtocolCapabilityError("ADS does not support local listen")

    async def interrogate(self, request: InterrogationRequest) -> Sequence[ProtocolSample]:
        del request
        raise ProtocolCapabilityError("ADS does not support interrogation")
