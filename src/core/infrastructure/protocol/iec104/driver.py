"""IEC104 协议适配器：业务关联与状态所有者，所有网络报文由 Session 接收。"""

from __future__ import annotations

import asyncio
import logging
import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from hat.drivers import iec104
from hat.drivers.iec101 import common as iec101

from core.application.errors import (
    ConfigError,
    ProtocolCapabilityError,
    ProtocolConnectionError,
    ProtocolError,
)
from core.application.port.protocol import ListenHandle, ProtocolSampleCallback, SubscriptionHandle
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
    WriteOutcome,
)
from core.application.sample_columns import ColumnCallback, SampleColumns
from core.application.write_window import may_send
from core.domain import ConnectionEndpoint, PointTable, ProtocolOptions
from core.infrastructure.protocol.mapping_barrier import MappingBarrier

from .codec import (
    build_command,
    decode_data,
    decode_sample,
    decode_timestamp,
    matches_monitoring_type,
)
from .config import parse_iec104_config
from .listener import _Listener
from .mapping import IEC104Point, build_iec104_index, validate_iec104_write_type
from .session import _IEC104Session

logger = logging.getLogger(__name__)
Address = tuple[int, int]


@dataclass
class _Read:
    point: IEC104Point
    result: asyncio.Future[ProtocolSample]


@dataclass
class _Control:
    result: asyncio.Future[iec104.CommandMsg]
    phase: str
    select: bool
    expected_command: object
    accepted: bool = False


@dataclass
class _Interrogation:
    result: asyncio.Future[None]
    kind: str
    group: int | None
    by_address: dict[Address, IEC104Point]
    accepted: bool = False
    samples: dict[Address, ProtocolSample] = field(default_factory=dict)
    columns: SampleColumns | None = None


class IEC104InterrogationIncompleteError(ProtocolError):
    def __init__(self, ca: int, samples: tuple[ProtocolSample, ...], reason: str):
        super().__init__(f"IEC104 interrogation ca={ca} incomplete: {reason}")
        self.common_address = ca
        self.samples = samples
        self.reason = reason
        self.completed = False


class IEC104Driver:
    """IEC104 主站。单 Session，按完整地址和站召区域关联响应。"""

    def __init__(
        self,
        endpoint: ConnectionEndpoint,
        point_table: PointTable,
        protocol_options: ProtocolOptions,
    ):
        if point_table.protocol.name != "iec104":
            raise ConfigError("IEC104 requires IEC104 point table")
        self._config = parse_iec104_config(endpoint, protocol_options)
        self._device_tz = ZoneInfo(self._config.timezone) if self._config.timezone else None
        self._by_id: dict[str, IEC104Point] = {}
        self._by_address: dict[Address, IEC104Point] = {}
        self._health_point_id: str | None = None
        self._state = ProtocolLifecycleState.DISCONNECTED
        self._install_point_table(point_table)
        self._point_table = point_table
        self._active_version: int | None = None
        self._lifecycle = asyncio.Lock()
        self._mapping_barrier = MappingBarrier()
        self._session: _IEC104Session | None = None
        self._read: dict[Address, _Read] = {}
        self._control: dict[Address, _Control] = {}
        self._interrogation: dict[int, _Interrogation] = {}
        self._listeners: set[_Listener] = set()
        self._listener_fault = False

    @property
    def state(self) -> ProtocolLifecycleState:
        return self._state

    def capabilities(self) -> frozenset[ProtocolCapability]:
        return frozenset(
            {
                ProtocolCapability.READ,
                ProtocolCapability.WRITE,
                ProtocolCapability.INTERROGATE,
                ProtocolCapability.LISTEN,
            }
        )

    def _install_point_table(self, point_table: PointTable) -> None:
        if point_table.protocol.name != "iec104":
            raise ConfigError("IEC104 point table protocol mismatch")
        by_id, by_address = build_iec104_index(list(point_table.points.values()))
        readable = (
            point.point_id
            for point in by_id.values()
            if point.type_id is not None and point.type_id.startswith("M_")
        )
        configured = self._config.health_point
        health_point_id: str | None
        if configured is not None:
            configured_point = by_id.get(configured)
            if (
                configured_point is None
                or configured_point.type_id is None
                or not configured_point.type_id.startswith("M_")
            ):
                raise ConfigError(f"IEC104 health point '{configured}' is not readable")
            health_point_id = configured
        else:
            health_point_id = next(readable, None)
        # 同步更新，不发生 await；在途请求持有旧 point/index 快照。
        # 复用相同地址的锁，避免旧请求与热更新后新请求并发占用同一 IOA。
        old_locks = getattr(self, "_locks", {})
        old_station_locks = getattr(self, "_station_locks", {})
        self._locks = {address: old_locks.get(address) or asyncio.Lock() for address in by_address}
        self._station_locks = {
            ca: old_station_locks.get(ca) or asyncio.Lock()
            for ca in {point.common_address for point in by_id.values()}
        }
        self._by_id, self._by_address = by_id, by_address
        self._health_point_id = health_point_id

    async def update_point_table(
        self, point_table: PointTable, *, timeout: float
    ) -> PointTableUpdateResult:
        """保持现有 IEC104 Session，隔离相关在途地址后切换整份索引。"""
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
        point_errors: tuple[PointTableIssue, ...] = ()
        verification_issued = False

        def result(status: PointTableUpdateStatus, message: str) -> PointTableUpdateResult:
            return PointTableUpdateResult(
                status=status,
                applied=applied,
                active_version=self._active_version,
                point_errors=point_errors,
                message=message,
                resource_state=state if state != "READY" or self.is_open() else "FAULTED",
                unverified_points=unverified,
                residual_resources=residual,
            )

        try:
            async with asyncio.timeout(timeout):
                async with self._mapping_barrier.write():
                    async with self._lifecycle:
                        if (
                            not self.is_open()
                            or self._state is not ProtocolLifecycleState.CONNECTED
                        ):
                            return result(
                                PointTableUpdateStatus.NOT_READY, "IEC104 session is not ready"
                            )
                        if point_table == self._point_table:
                            return result(PointTableUpdateStatus.UNCHANGED, "point table unchanged")
                        if point_table.protocol.name != "iec104":
                            return result(
                                PointTableUpdateStatus.VALIDATION_FAILED,
                                "IEC104 point table protocol mismatch",
                            )
                        try:
                            next_by_id, next_by_address = build_iec104_index(
                                list(point_table.points.values())
                            )
                            if self._config.health_point is not None:
                                health = next_by_id.get(self._config.health_point)
                                if (
                                    health is None
                                    or health.type_id is None
                                    or not health.type_id.startswith("M_")
                                ):
                                    raise ConfigError(
                                        "IEC104 configured health point is not readable"
                                    )
                        except (ConfigError, ValueError) as exc:
                            return result(PointTableUpdateStatus.VALIDATION_FAILED, str(exc))

                        changed = frozenset(
                            point_id
                            for point_id in self._by_id.keys() | next_by_id.keys()
                            if self._by_id.get(point_id) != next_by_id.get(point_id)
                        )
                        affected_addresses = {
                            (point.common_address, point.ioa)
                            for point_id in changed
                            for point in (self._by_id.get(point_id), next_by_id.get(point_id))
                            if point is not None
                        }
                        # 等待受影响地址的在途操作完成；不得让旧响应错误交付新点。
                        while any(
                            address in self._read or address in self._control
                            for address in affected_addresses
                        ):
                            await asyncio.sleep(0.01)
                        # 监视点使用已存在的 C_RD 请求关联，不执行控制写入。
                        session = self._require_session()
                        unverified = tuple(
                            sorted(
                                point_id
                                for point_id in changed & next_by_id.keys()
                                if not (
                                    (type_id := next_by_id[point_id].type_id)
                                    and type_id.startswith("M_")
                                )
                            )
                        )
                        for point_id in sorted(changed & next_by_id.keys()):
                            point = next_by_id[point_id]
                            if point.type_id is None or not point.type_id.startswith("M_"):
                                continue
                            key = (point.common_address, point.ioa)
                            future: asyncio.Future[ProtocolSample] = (
                                asyncio.get_running_loop().create_future()
                            )
                            pending = _Read(point, future)
                            self._read[key] = pending
                            try:
                                verification_issued = True
                                await session.send(
                                    [
                                        iec104.ReadMsg(
                                            is_test=False,
                                            originator_address=0,
                                            asdu_address=point.common_address,
                                            io_address=point.ioa,
                                            cause=iec104.ReadReqCause.REQUEST,
                                        ),
                                    ]
                                )
                                await asyncio.wait_for(future, timeout=self._config.read_timeout)
                                verification_issued = False
                            except (
                                ProtocolError,
                                ProtocolConnectionError,
                                OSError,
                                TimeoutError,
                            ) as exc:
                                # 无响应的 C_RD 可能稍后到达；旧 Session 不再允许
                                # 复用相同 CA/IOA 关联新读请求，必须先安全 close。
                                if isinstance(
                                    exc,
                                    TimeoutError | ProtocolConnectionError | OSError,
                                ):
                                    self._state = ProtocolLifecycleState.FAULTED
                                    state = "FAULTED"
                                point_errors = (
                                    PointTableIssue(
                                        point_id=point_id,
                                        code=type(exc).__name__,
                                        message="IEC104 online read verification was not confirmed",
                                        phase="verification",
                                    ),
                                )
                                return result(
                                    PointTableUpdateStatus.VERIFICATION_FAILED,
                                    "IEC104 monitoring point verification was inconclusive",
                                )
                            finally:
                                if self._read.get(key) is pending:
                                    self._read.pop(key, None)

                        affected = [
                            listener
                            for listener in tuple(self._listeners)
                            if listener.point_ids & changed
                        ]
                        # 等待已经执行中的回调，不在提交后交付旧映射批次。
                        locked: list[_Listener] = []
                        try:
                            for listener in affected:
                                await listener.delivery_lock.acquire()
                                locked.append(listener)
                            self._install_point_table(point_table)
                            self._point_table = point_table
                            self._active_version = (self._active_version or 0) + 1
                            applied = True
                            for listener in affected:
                                listener.generation += 1
                                listener.point_ids = frozenset(
                                    listener.point_ids & next_by_id.keys()
                                )
                                while not listener.queue.empty():
                                    listener.queue.get_nowait()
                        finally:
                            for listener in reversed(locked):
                                listener.delivery_lock.release()
                        return result(PointTableUpdateStatus.SUCCESS, "IEC104 point table applied")
        except asyncio.CancelledError:
            # 取消时 C_RD 可能已发送，禁止直接重用旧关联。
            if verification_issued:
                self._state = ProtocolLifecycleState.FAULTED
            raise
        except TimeoutError:
            if verification_issued:
                self._state = ProtocolLifecycleState.FAULTED
                state = "FAULTED"
            return result(PointTableUpdateStatus.TIMEOUT, "IEC104 update deadline expired")

    def is_open(self) -> bool:
        return (
            self._state is ProtocolLifecycleState.CONNECTED
            and self._session is not None
            and self._session.is_open
        )

    async def connect(self) -> None:
        async with self._mapping_barrier.write(), self._lifecycle:
            if self.is_open():
                return
            if self._state is ProtocolLifecycleState.FAULTED:
                raise ProtocolConnectionError("IEC104 driver requires successful cleanup")
            if self._session is not None:
                raise ProtocolConnectionError("IEC104 previous session must close first")
            self._state = ProtocolLifecycleState.CONNECTING
            c = self._config
            session: _IEC104Session | None = None
            try:
                session = _IEC104Session(
                    c.host,
                    c.port,
                    t1=c.t1,
                    t2=c.t2,
                    t3=c.t3,
                    k=c.k,
                    w=c.w,
                    on_message=lambda msg: self._dispatch(session, msg),
                    on_disconnect=lambda exc: self._disconnect(session, exc),
                )
                self._session = session
                await asyncio.wait_for(session.open(), timeout=c.t0)
                if not session.is_open:
                    raise ProtocolConnectionError("IEC104 session lost during STARTDT")
            except BaseException as exc:
                await self._close_locked()
                if isinstance(exc, OSError | TimeoutError):
                    raise ProtocolConnectionError(
                        f"IEC104 connection failed: {exc or type(exc).__name__}"
                    ) from exc
                raise
            self._state = ProtocolLifecycleState.CONNECTED
            if self._active_version is None:
                self._active_version = 1

    async def close(self) -> None:
        async with self._mapping_barrier.write(), self._lifecycle:
            await self._close_locked()

    async def _close_locked(self) -> None:
        """Release the owned session; caller holds the lifecycle lock."""
        self._state = ProtocolLifecycleState.CLOSING
        self._fail_all(ProtocolConnectionError("IEC104 session closed"))
        try:
            if self._session is not None:
                await self._session.close()
                self._session = None
            for listener in tuple(self._listeners):
                await listener.close()
        except BaseException:
            self._state = ProtocolLifecycleState.FAULTED
            raise
        self._listener_fault = False
        self._state = ProtocolLifecycleState.DISCONNECTED

    def _disconnect(self, session: _IEC104Session | None, exc: BaseException) -> None:
        if session is not self._session:
            return
        self._fail_all(ProtocolConnectionError(f"IEC104 connection lost: {exc}"))
        self._state = ProtocolLifecycleState.CLOSING

    def _fail_all(self, exc: Exception) -> None:
        futures = (
            [x.result for x in self._read.values()]
            + [x.result for x in self._control.values()]
            + [x.result for x in self._interrogation.values()]
        )
        for future in futures:
            if not future.done():
                future.set_exception(exc)
        self._read.clear()
        self._control.clear()
        self._interrogation.clear()

    async def _isolate(self, session: _IEC104Session) -> None:
        async with self._lifecycle:
            if session is self._session:
                await self._close_locked()

    def _point(self, key: str) -> IEC104Point:
        try:
            return self._by_id[key]
        except KeyError as exc:
            raise ConfigError(f"IEC104 point not configured: {key}") from exc

    async def health(self) -> ConnectionHealth:
        """被动探测连接与 Listener，不能由 Watchdog 健康检查发 C_RD。"""
        if not self.is_open():
            return ConnectionHealth(False, "IEC104 session unavailable")
        if self._listener_fault or any(
            listener.failed or listener.task.done() for listener in self._listeners
        ):
            return ConnectionHealth(False, "IEC104 listener stopped; acquisition recovery required")
        return ConnectionHealth(True)

    async def read_one(self, point_id: str) -> ProtocolSample:
        async with self._mapping_barrier.read():
            point = self._point(point_id)
            if point.type_id is None or not point.type_id.startswith("M_"):
                raise ConfigError("active read requires an explicit monitoring M_* Type ID")
            session = self._require_session()
            key = (point.common_address, point.ioa)
            lock = self._locks[key]
            async with lock:
                if not session.is_open:
                    raise ProtocolConnectionError("IEC104 session is closing")
                future: asyncio.Future[ProtocolSample] = asyncio.get_running_loop().create_future()
                pending = _Read(point, future)
                self._read[key] = pending
                try:
                    await session.send(
                        [
                            iec104.ReadMsg(
                                is_test=False,
                                originator_address=0,
                                asdu_address=point.common_address,
                                io_address=point.ioa,
                                cause=iec104.ReadReqCause.REQUEST,
                            ),
                        ]
                    )
                    return await asyncio.wait_for(future, timeout=self._config.read_timeout)
                except (
                    TimeoutError,
                    ProtocolConnectionError,
                    ProtocolError,
                    asyncio.CancelledError,
                ):
                    await asyncio.shield(self._isolate(session))
                    raise
                finally:
                    if self._read.get(key) is pending:
                        self._read.pop(key, None)

    async def read_many(self, point_ids: Sequence[str]) -> tuple[ProtocolSample, ...]:
        del point_ids
        raise ProtocolCapabilityError("IEC104 does not support native batch reads")

    def _require_session(self) -> _IEC104Session:
        if not self.is_open():
            raise ProtocolConnectionError("IEC104 session unavailable")
        assert self._session is not None
        return self._session

    async def write_one(self, write: ProtocolWrite) -> ProtocolWriteResult:
        sent: list[datetime] = []
        async with self._mapping_barrier.read():
            point = self._point(write.point)
            try:
                validate_iec104_write_type(point)
                command = build_command(point, write.value)
            except (TypeError, ValueError, ConfigError) as exc:
                return ProtocolWriteResult(write.point, WriteOutcome.CONFIRMED_FAILURE, str(exc))
            session = self._require_session()
            key = (point.common_address, point.ioa)
            lock = self._locks[key]
            async with lock:
                if not session.is_open:
                    raise ProtocolConnectionError("IEC104 session is closing")
                try:
                    if not may_send():
                        return ProtocolWriteResult(
                            write.point, WriteOutcome.CONFIRMED_FAILURE, "EXPIRED"
                        )
                    selected: object | None = None
                    if point.command_mode == "select_execute":
                        selected = command._replace(select=True)
                        accepted = await self._control_phase(
                            session, point, selected, "select", "act_con"
                        )
                        if not accepted:
                            return ProtocolWriteResult(
                                write.point, WriteOutcome.CONFIRMED_FAILURE, "SELECT rejected"
                            )
                        if write.before_execute is not None:
                            try:
                                await write.before_execute()
                            except Exception:
                                await self._isolate(session)
                                raise
                    accepted = await self._control_phase(
                        session, point, command, "execute", point.confirmation, sent
                    )
                    return ProtocolWriteResult(
                        write.point,
                        WriteOutcome.CONFIRMED_SUCCESS
                        if accepted
                        else WriteOutcome.CONFIRMED_FAILURE,
                        dispatched_at=sent[0] if sent else None,
                        termination_confirmed=accepted and point.confirmation == "act_term",
                    )
                except (TimeoutError, ProtocolError, asyncio.CancelledError) as exc:
                    await asyncio.shield(self._isolate(session))
                    if isinstance(exc, asyncio.CancelledError):
                        raise
                    reason = exc or type(exc).__name__
                    return ProtocolWriteResult(
                        write.point,
                        WriteOutcome.UNKNOWN,
                        f"IEC104 write outcome unknown; command may have executed: {reason}",
                        dispatched_at=sent[0] if sent else None,
                    )

    async def _control_phase(
        self,
        session: _IEC104Session,
        point: IEC104Point,
        command: object,
        phase: str,
        confirmation: str,
        sent: list[datetime] | None = None,
    ) -> bool:
        key = (point.common_address, point.ioa)
        future: asyncio.Future[iec104.CommandMsg] = asyncio.get_running_loop().create_future()
        pending = _Control(future, confirmation, bool(getattr(command, "select", False)), command)
        self._control[key] = pending
        try:
            await session.send(
                [
                    iec104.CommandMsg(
                        is_test=False,
                        originator_address=0,
                        asdu_address=point.common_address,
                        io_address=point.ioa,
                        command=command,
                        is_negative_confirm=False,
                        time=None,
                        cause=iec104.CommandReqCause.ACTIVATION,
                    ),
                ]
            )
            if sent is not None:
                sent.append(datetime.now(UTC))
            response = await asyncio.wait_for(future, timeout=self._config.command_timeout)
            if (
                phase == "execute"
                and response.cause == iec104.CommandResCause.ACTIVATION_TERMINATION
                and response.is_negative_confirm
            ):
                raise ProtocolError("IEC104 execute terminated negatively; outcome unknown")
            rejected = response.is_negative_confirm or response.cause in (
                iec104.CommandResCause.UNKNOWN_TYPE,
                iec104.CommandResCause.UNKNOWN_CAUSE,
                iec104.CommandResCause.UNKNOWN_ASDU_ADDRESS,
                iec104.CommandResCause.UNKNOWN_IO_ADDRESS,
            )
            return not rejected
        finally:
            if self._control.get(key) is pending:
                self._control.pop(key, None)

    async def write_many(self, writes: Sequence[ProtocolWrite]) -> tuple[ProtocolWriteResult, ...]:
        del writes
        raise ProtocolCapabilityError("IEC104 has no native atomic batch write")

    async def interrogate(self, request: InterrogationRequest) -> tuple[ProtocolSample, ...]:
        return await self._interrogate(request, None)

    async def interrogate_columns(self, columns: SampleColumns) -> None:
        """只接纳本次总召，缺失列保持未采集。"""
        columns.reset()
        await self._interrogate(InterrogationRequest(), columns)

    async def _interrogate(
        self, request: InterrogationRequest, columns: SampleColumns | None
    ) -> tuple[ProtocolSample, ...]:
        async with self._mapping_barrier.read():
            addresses = (
                (request.common_address,)
                if request.common_address is not None
                else tuple(sorted({point.common_address for point in self._by_id.values()}))
            )
            unknown = set(addresses) - self._station_locks.keys()
            if unknown:
                raise ConfigError(f"IEC104 CA not configured in point table: {sorted(unknown)}")
            results: list[ProtocolSample] = []
            deadline = asyncio.get_running_loop().time() + self._config.interrogation_timeout
            for ca in addresses:
                session = self._require_session()
                lock = self._station_locks[ca]
                async with lock:
                    if not session.is_open:
                        raise ProtocolConnectionError("IEC104 session is closing")
                    future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
                    pending = _Interrogation(
                        future, request.kind, request.group, self._by_address, columns=columns
                    )
                    self._interrogation[ca] = pending
                    try:
                        if request.kind == "station":
                            message = iec104.InterrogationMsg(
                                is_test=False,
                                originator_address=0,
                                asdu_address=ca,
                                request=20 if request.group is None else 20 + request.group,
                                is_negative_confirm=False,
                                cause=iec104.CommandReqCause.ACTIVATION,
                            )
                        else:
                            message = iec104.CounterInterrogationMsg(
                                is_test=False,
                                originator_address=0,
                                asdu_address=ca,
                                request=5 if request.group is None else request.group,
                                freeze=iec104.FreezeCode.READ,
                                is_negative_confirm=False,
                                cause=iec104.CommandReqCause.ACTIVATION,
                            )
                        async with asyncio.timeout_at(deadline):
                            await session.send([message])
                            await future
                        results.extend(pending.samples.values())
                    except (TimeoutError, ProtocolError, asyncio.CancelledError) as exc:
                        await asyncio.shield(self._isolate(session))
                        if isinstance(exc, asyncio.CancelledError):
                            raise
                        raise IEC104InterrogationIncompleteError(
                            ca, (*results, *pending.samples.values()), str(exc)
                        ) from exc
                    finally:
                        if self._interrogation.get(ca) is pending:
                            self._interrogation.pop(ca, None)
            return tuple(results)

    def subscribe(
        self,
        point_ids: Sequence[str],
        callback: ProtocolSampleCallback,
        *,
        interval: float | None = None,
    ) -> SubscriptionHandle:
        del point_ids, callback, interval
        raise ProtocolCapabilityError("IEC104 does not support remote subscriptions")

    async def listen(
        self,
        point_ids: Sequence[str],
        callback: ProtocolSampleCallback,
        *,
        interval: float | None = None,
    ) -> ListenHandle:
        async with self._mapping_barrier.read():
            del interval
            self._require_session()
            selected = frozenset(
                point_ids
                or (
                    ident
                    for ident, point in self._by_id.items()
                    if point.type_id is None or point.type_id.startswith("M_")
                )
            )
            for point_id in selected:
                point = self._point(point_id)
                if point.type_id is not None and not point.type_id.startswith("M_"):
                    raise ConfigError(f"IEC104 point '{point_id}' is not a monitoring point")
            listener = _Listener(
                self, selected, callback, queue_capacity=self._config.listener_queue_capacity
            )
            self._listeners.add(listener)
            return listener

    def _dispatch(self, session: _IEC104Session | None, messages: object) -> None:
        if session is not self._session or session is None:
            return
        if not isinstance(messages, tuple | list):
            raise ProtocolError("IEC104 receive callback must deliver a message batch")
        samples: list[ProtocolSample] = []
        columns: dict[_Listener, SampleColumns] = {}
        listeners = tuple(self._listeners)
        legacy = any(not isinstance(listener.callback, ColumnCallback) for listener in listeners)
        received_at = datetime.now(UTC)
        for msg in messages:
            try:
                if isinstance(msg, iec104.DataMsg):
                    cot = getattr(msg.cause, "value", msg.cause)
                    if cot == 5:
                        self._handle_read(msg, received_at)
                    elif 20 <= cot <= 41:
                        # Interrogation COTs belong exclusively to the active
                        # interrogation request. They are not spontaneous
                        # Listener notifications; avoid duplicate downstream delivery.
                        self._handle_interrogation(msg, received_at)
                    elif cot in (1, 2, 3):
                        if legacy:
                            sample = self._handle_listen(msg, received_at)
                            if sample is None:
                                continue
                            samples.append(sample)
                            clock = sample.timestamp_source
                            name, scalar, q, stamp = (
                                sample.point_id,
                                sample.value,
                                sample.quality,
                                sample.timestamp,
                            )
                        else:
                            point = self._by_address.get((msg.asdu_address, msg.io_address))
                            if (
                                msg.is_test
                                or point is None
                                or not matches_monitoring_type(point.type_id, msg)
                            ):
                                continue
                            name = point.point_id
                            stamp, clock = decode_timestamp(
                                msg, receive_time=received_at, device_tz=self._device_tz
                            )
                            scalar, q = decode_data(msg.data)
                        for listener in listeners:
                            if (
                                isinstance(listener.callback, ColumnCallback)
                                and name in listener.point_ids
                            ):
                                buf = columns.get(listener)
                                if buf is None or buf.received[buf.positions[name]] is not None:
                                    if buf:
                                        listener.offer(buf)
                                    buf = SampleColumns(listener.callback.ids)
                                    columns[listener] = buf
                                buf.put(
                                    name,
                                    scalar,
                                    q,
                                    stamp,
                                    received_at,
                                    device_clock=clock == "device",
                                )
                    else:
                        logger.debug("IEC104 monitoring COT not routed: %s", cot)
                elif isinstance(msg, iec104.CommandMsg):
                    self._handle_write(msg)
                elif isinstance(msg, iec104.InterrogationMsg | iec104.CounterInterrogationMsg):
                    self._handle_interrogation(msg, received_at)
                elif isinstance(msg, iec104.ReadMsg):
                    self._handle_read(msg, received_at)
            except Exception:
                logger.exception("IEC104 invalid incoming message dropped")
        if samples:
            batch = tuple(samples)
            for listener in listeners:
                if not isinstance(listener.callback, ColumnCallback):
                    listener.offer(batch)
        for listener, buf in columns.items():
            listener.offer(buf)

    def _handle_read(self, msg: iec104.DataMsg | iec104.ReadMsg, received_at: datetime) -> None:
        if msg.is_test:
            return
        key = (msg.asdu_address, msg.io_address)
        pending = self._read.get(key)
        if pending is None or pending.result.done():
            return
        if isinstance(msg, iec104.ReadMsg):
            if getattr(msg.cause, "value", msg.cause) in (44, 45, 46, 47):
                pending.result.set_exception(ProtocolError(f"IEC104 read rejected: {msg.cause}"))
            return
        if not matches_monitoring_type(pending.point.type_id, msg):
            pending.result.set_exception(ProtocolError("IEC104 active read Type ID mismatch"))
            return
        try:
            sample = decode_sample(
                pending.point.point_id,
                msg,
                receive_time=received_at,
                device_tz=self._device_tz,
            )
        except (ValueError, TypeError) as exc:
            pending.result.set_exception(ProtocolError(f"IEC104 read decode failed: {exc}"))
        else:
            pending.result.set_result(sample)

    def _handle_listen(self, msg: iec104.DataMsg, received_at: datetime) -> ProtocolSample | None:
        if msg.is_test:
            return None
        key = (msg.asdu_address, msg.io_address)
        point = self._by_address.get(key)
        if point is None or not matches_monitoring_type(point.type_id, msg):
            return None
        try:
            return decode_sample(
                point.point_id,
                msg,
                receive_time=received_at,
                device_tz=self._device_tz,
            )
        except (ValueError, TypeError):
            logger.warning("IEC104 unsupported point data: %s", key)
            return None

    @staticmethod
    def _matches_cause(pending: _Interrogation, cause: object) -> bool:
        if pending.kind == "station":
            expected = 20 if pending.group is None else 20 + pending.group
            return getattr(cause, "value", cause) == expected
        expected = 37 if pending.group is None else 37 + pending.group
        return getattr(cause, "value", cause) == expected

    @staticmethod
    def _same_command(expected: object, received: object) -> bool:
        """按命令类型和控制位匹配回显，仅接受量化后线路编码相同的值。"""
        if type(expected) is not type(received):
            return False
        if bool(getattr(expected, "select", False)) != bool(getattr(received, "select", False)):
            return False
        if isinstance(expected, iec101.NormalizedCommand) and isinstance(
            received, iec101.NormalizedCommand
        ):
            return bool(round(expected.value.value * 32767) == round(received.value.value * 32767))
        if isinstance(expected, iec101.FloatingCommand) and isinstance(
            received, iec101.FloatingCommand
        ):
            # C_SE_NC_1 在线路上使用 IEEE 754 单精度。相邻编码也可能落在相对误差内。
            return struct.pack("<f", expected.value.value) == struct.pack(
                "<f", received.value.value
            )
        return expected == received

    def _handle_write(self, msg: iec104.CommandMsg) -> None:
        key = (msg.asdu_address, msg.io_address)
        pending = self._control.get(key)
        if pending is None or pending.result.done() or msg.is_test or msg.originator_address != 0:
            return
        if bool(getattr(msg.command, "select", False)) != pending.select:
            return
        if not self._same_command(pending.expected_command, msg.command):
            return
        unknown_cause = msg.cause in (
            iec104.CommandResCause.UNKNOWN_TYPE,
            iec104.CommandResCause.UNKNOWN_CAUSE,
            iec104.CommandResCause.UNKNOWN_ASDU_ADDRESS,
            iec104.CommandResCause.UNKNOWN_IO_ADDRESS,
        )
        if unknown_cause:
            pending.result.set_result(msg)
        elif msg.cause == iec104.CommandResCause.ACTIVATION_CONFIRMATION:
            if msg.is_negative_confirm or pending.phase == "act_con":
                pending.result.set_result(msg)
            else:
                pending.accepted = True
        elif (
            msg.cause == iec104.CommandResCause.ACTIVATION_TERMINATION
            and pending.phase == "act_term"
            and pending.accepted
        ):
            pending.result.set_result(msg)

    def _handle_interrogation(
        self,
        msg: iec104.DataMsg | iec104.InterrogationMsg | iec104.CounterInterrogationMsg,
        received_at: datetime,
    ) -> None:
        if msg.is_test:
            return
        ca = msg.asdu_address
        pending = self._interrogation.get(ca)
        if pending is None:
            return
        if isinstance(msg, iec104.DataMsg):
            if not pending.accepted or not self._matches_cause(pending, msg.cause):
                return
            key = (ca, msg.io_address)
            point = pending.by_address.get(key)
            if point is None or not matches_monitoring_type(point.type_id, msg):
                return
            try:
                if pending.columns is not None:
                    if point.point_id not in pending.columns.positions:
                        if not pending.result.done():
                            pending.result.set_exception(
                                ProtocolError("IEC104 interrogation returned foreign point")
                            )
                        return
                    stamp, clock = decode_timestamp(
                        msg, receive_time=received_at, device_tz=self._device_tz
                    )
                    value, quality = decode_data(msg.data)
                    pending.columns.put(
                        point.point_id,
                        value,
                        quality,
                        stamp,
                        received_at,
                        replace=True,
                        device_clock=clock == "device",
                    )
                    return
                pending.samples[key] = decode_sample(
                    point.point_id,
                    msg,
                    receive_time=received_at,
                    device_tz=self._device_tz,
                )
            except (ValueError, TypeError):
                logger.warning("IEC104 interrogation sample decode failed: %s", key)
            return

        if isinstance(msg, iec104.InterrogationMsg) != (pending.kind == "station"):
            return
        expected_request = (
            (20 if pending.group is None else 20 + pending.group)
            if pending.kind == "station"
            else (5 if pending.group is None else pending.group)
        )
        if msg.request != expected_request:
            return
        if isinstance(msg, iec104.CounterInterrogationMsg) and msg.freeze != iec104.FreezeCode.READ:
            return
        if msg.cause in (
            iec104.CommandResCause.UNKNOWN_TYPE,
            iec104.CommandResCause.UNKNOWN_CAUSE,
            iec104.CommandResCause.UNKNOWN_ASDU_ADDRESS,
            iec104.CommandResCause.UNKNOWN_IO_ADDRESS,
        ):
            if not pending.result.done():
                pending.result.set_exception(
                    ProtocolError(f"IEC104 interrogation rejected: {msg.cause}")
                )
        elif msg.cause == iec104.CommandResCause.ACTIVATION_CONFIRMATION:
            if msg.is_negative_confirm and not pending.result.done():
                pending.result.set_exception(ProtocolError("IEC104 interrogation rejected"))
            else:
                pending.accepted = True
        elif msg.cause == iec104.CommandResCause.ACTIVATION_TERMINATION and pending.accepted:
            if not pending.result.done() and msg.is_negative_confirm:
                pending.result.set_exception(
                    ProtocolError("IEC104 interrogation negatively terminated")
                )
            elif not pending.result.done():
                pending.result.set_result(None)
