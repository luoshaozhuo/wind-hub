"""IEC 60870-5-104 Server using the production hat-drivers protocol stack.

A Gateway Task owns exactly one listener. Each point is identified by (CA, IOA).
Measurement quality is INVALID until a genuine Gateway value is available.
ACT_CON acknowledges acceptance. Configured ACT_TERM requires matching execution proof.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from time import monotonic
from typing import Any

from hat.drivers import iec104, net
from hat.drivers.iec101 import common as iec101

from industrial_gateway.application.ports.runtime import WriteCallback
from industrial_gateway.application.variable_store import Scalar, VariableStore, validate_value

_LOG = logging.getLogger(__name__)

_MONITOR_TYPES = {
    "M_SP_NA_1",
    "M_SP_TB_1",
    "M_ME_NA_1",
    "M_ME_TD_1",
    "M_ME_NB_1",
    "M_ME_TE_1",
    "M_ME_NC_1",
    "M_ME_TF_1",
}
_COMMAND_TYPES = {
    "C_SC_NA_1",
    "C_DC_NA_1",
    "C_SE_NA_1",
    "C_SE_NB_1",
    "C_SE_NC_1",
}
_TIMED_TYPES = {"M_SP_TB_1", "M_ME_TD_1", "M_ME_TE_1", "M_ME_TF_1"}


@dataclass(frozen=True, slots=True)
class IEC104Binding:
    point_id: str
    ca: int
    ioa: int
    type_id: str
    data_type: str
    select_execute: bool
    terminate: bool = False


def _measurement(
    binding: IEC104Binding, value: Scalar | None, cause: iec101.DataResCause
) -> iec101.DataMsg:
    invalid = value is None
    raw: bool | int | float = 0 if invalid else value  # type: ignore[assignment]
    if binding.type_id.startswith("M_SP_"):
        data: iec101.Data = iec101.SingleData(
            iec101.SingleValue.ON if bool(raw) else iec101.SingleValue.OFF,
            iec101.IndicationQuality(invalid, False, False, False),
        )
    else:
        quality = iec101.MeasurementQuality(invalid, False, False, False, False)
        if binding.type_id.startswith("M_ME_NC_") or binding.type_id == "M_ME_TF_1":
            data = iec101.FloatingData(iec101.FloatingValue(float(raw)), quality)
        elif binding.type_id.startswith("M_ME_NB_") or binding.type_id == "M_ME_TE_1":
            if not invalid and not -32768 <= int(raw) <= 32767:
                raise ValueError("IEC104 scaled measurement outside signed 16-bit range")
            data = iec101.ScaledData(iec101.ScaledValue(int(raw)), quality)
        else:
            if not invalid and not -1.0 <= float(raw) < 1.0:
                raise ValueError("IEC104 normalized measurement outside [-1,1)")
            data = iec101.NormalizedData(iec101.NormalizedValue(float(raw)), quality)
    timestamp = (
        iec104.time_from_datetime(datetime.now(UTC)) if binding.type_id in _TIMED_TYPES else None
    )
    return iec101.DataMsg(
        is_test=False,
        originator_address=0,
        asdu_address=binding.ca,
        io_address=binding.ioa,
        data=data,
        time=timestamp,
        cause=cause,
    )


def _safe_measurement(
    binding: IEC104Binding, value: Scalar | None, cause: iec101.DataResCause
) -> iec101.DataMsg:
    """Degrade out-of-range values to INVALID quality instead of killing the reporter."""
    try:
        return _measurement(binding, value, cause)
    except (TypeError, ValueError):
        return _measurement(binding, None, cause)


def _command_value(binding: IEC104Binding, command: iec101.Command) -> Scalar:
    kind = binding.type_id
    if kind == "C_SC_NA_1" and isinstance(command, iec101.SingleCommand):
        return command.value is iec101.SingleValue.ON
    if kind == "C_DC_NA_1" and isinstance(command, iec101.DoubleCommand):
        if command.value not in {iec101.DoubleValue.OFF, iec101.DoubleValue.ON}:
            raise ValueError("invalid double command")
        return 1 if command.value is iec101.DoubleValue.OFF else 2
    if kind == "C_SE_NA_1" and isinstance(command, iec101.NormalizedCommand):
        return float(command.value.value)
    if kind == "C_SE_NB_1" and isinstance(command, iec101.ScaledCommand):
        return int(command.value.value)
    if kind == "C_SE_NC_1" and isinstance(command, iec101.FloatingCommand):
        return float(command.value.value)
    raise ValueError("IEC104 command type does not match the configured point")


class DeviceIEC104Server:
    """One bounded asynchronous IEC104 listener with no simulated acknowledgements."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        variables: Mapping[str, Any],
        store: VariableStore,
        on_write: WriteCallback,
        allowed_writes: frozenset[str],
        read_stale_after_ms: int | None = None,
    ) -> None:
        self._host = host
        self._port = port
        self._store = store
        self._read_stale_after_ms = read_stale_after_ms
        self._on_write = on_write
        self._allowed_writes = allowed_writes
        self._server: net.Server | None = None
        self._connections: set[iec104.Connection] = set()
        self._reporter: asyncio.Task[None] | None = None
        self._bindings: dict[tuple[int, int], IEC104Binding] = {}
        self._monitor: dict[tuple[int, int], IEC104Binding] = {}
        for name, variable in variables.items():
            address = variable.address
            ca, ioa, kind = address.get("ca"), address.get("ioa"), address.get("type")
            if type(ca) is not int or not 1 <= ca <= 65534:
                raise ValueError(f"IEC104 {name} has invalid common address")
            if type(ioa) is not int or not 0 <= ioa <= 16777215:
                raise ValueError(f"IEC104 {name} has invalid information address")
            if not isinstance(kind, str) or kind not in _MONITOR_TYPES | _COMMAND_TYPES:
                raise ValueError(f"IEC104 {name} uses unsupported ASDU type {kind}")
            dtype = variable.data_type
            if kind.startswith(("M_SP_", "C_SC_")) and dtype != "bool":
                raise ValueError(f"IEC104 {name} needs bool for single-point ASDU")
            if kind.startswith(("M_ME_NB_", "M_ME_TE_", "C_SE_NB_")) and dtype not in {
                "int16",
                "int32",
                "int64",
            }:
                raise ValueError(f"IEC104 {name} needs signed integer for scaled ASDU")
            if kind.startswith(("M_ME_NA_", "M_ME_TD_", "C_SE_NA_")) and dtype not in {
                "float32",
                "float64",
            }:
                raise ValueError(f"IEC104 {name} needs float for normalized ASDU")
            if kind.startswith(("M_ME_NC_", "M_ME_TF_", "C_SE_NC_")) and dtype not in {
                "float32",
                "float64",
            }:
                raise ValueError(f"IEC104 {name} needs float for floating ASDU")
            if kind == "C_DC_NA_1" and dtype not in {"int16", "int32"}:
                raise ValueError(f"IEC104 {name} needs integer for double command")
            key = (ca, ioa)
            if key in self._bindings:
                raise ValueError(f"IEC104 duplicate CA/IOA {key}")
            mode = address.get("command_mode")
            if mode not in (None, "", "direct", "select_execute"):
                raise ValueError(f"IEC104 {name} has unsupported command mode")
            confirmation = address.get("confirmation")
            if confirmation not in (None, "", "act_con", "act_term"):
                raise ValueError(f"IEC104 {name} invalid confirmation")
            binding = IEC104Binding(
                point_id=name,
                ca=ca,
                ioa=ioa,
                type_id=kind,
                data_type=variable.data_type,
                select_execute=mode == "select_execute",
                terminate=kind not in _MONITOR_TYPES and confirmation != "act_con",
            )
            self._bindings[key] = binding
            if kind in _MONITOR_TYPES:
                self._monitor[key] = binding
        if not self._bindings:
            raise ValueError("IEC104 listener requires at least one mapped point")

    @property
    def is_serving(self) -> bool:
        return self._server is not None and self._server.is_open

    async def start(self) -> None:
        if self._server is not None:
            raise RuntimeError("IEC104 listener already running")
        server = await iec104.listen(
            self._on_connection, addr=net.TcpAddress(self._host, self._port)
        )
        self._server = server
        self._reporter = asyncio.create_task(self._report_changes(), name="iec104-gateway-report")

    async def stop(self) -> None:
        if self._server is None:
            return
        server = self._server
        reporter = self._reporter
        if reporter is not None:
            reporter.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await reporter
        await server.async_close()
        for connection in tuple(self._connections):
            await connection.async_close()
        self._connections.clear()
        self._server = None
        self._reporter = None

    async def _on_connection(self, conn: iec104.Connection) -> None:
        self._connections.add(conn)
        selected: dict[tuple[int, int], tuple[Scalar, float]] = {}
        try:
            while self._server is not None:
                messages = await conn.receive()
                for message in messages:
                    if isinstance(message, iec101.InterrogationMsg):
                        await self._interrogate(conn, message)
                    elif isinstance(message, iec101.ReadMsg):
                        key = message.asdu_address, message.io_address
                        binding = self._monitor.get(key)
                        if binding is not None and not message.is_test:
                            await conn.send(
                                [
                                    _safe_measurement(
                                        binding,
                                        self._measurement_value(binding.point_id),
                                        iec101.DataResCause.REQUEST,
                                    )
                                ]
                            )
                    elif isinstance(message, iec104.CommandMsg):
                        await self._command(conn, message, selected)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOG.exception("IEC104 client session failed")
        finally:
            self._connections.discard(conn)
            await conn.async_close()

    async def _interrogate(self, conn: iec104.Connection, request: iec101.InterrogationMsg) -> None:
        valid = (
            not request.is_test
            and request.cause is iec101.CommandReqCause.ACTIVATION
            and request.request == 20
            and any(ca == request.asdu_address for ca, _ in self._monitor)
        )
        await conn.send(
            [
                request._replace(
                    is_negative_confirm=not valid,
                    cause=iec101.CommandResCause.ACTIVATION_CONFIRMATION,
                )
            ]
        )
        if not valid:
            return
        for binding in self._monitor.values():
            if binding.ca != request.asdu_address:
                continue
            await conn.send(
                [
                    _safe_measurement(
                        binding,
                        self._measurement_value(binding.point_id),
                        iec101.DataResCause.INTERROGATED_STATION,
                    )
                ]
            )
        await conn.send(
            [
                request._replace(
                    is_negative_confirm=False,
                    cause=iec101.CommandResCause.ACTIVATION_TERMINATION,
                )
            ]
        )

    async def _command(
        self,
        conn: iec104.Connection,
        message: iec104.CommandMsg,
        selected: dict[tuple[int, int], tuple[Scalar, float]],
    ) -> None:
        key = message.asdu_address, message.io_address
        binding = self._bindings.get(key)
        check = None
        accepted = False
        if (
            binding is not None
            and binding.type_id in _COMMAND_TYPES
            and binding.point_id in self._allowed_writes
            and not message.is_test
            and message.cause is iec101.CommandReqCause.ACTIVATION
        ):
            try:
                if not self._store.source_available():
                    raise ValueError("source unavailable")
                value = _command_value(binding, message.command)
                validate_value(binding.data_type, value)
                if message.command.select:
                    if binding.select_execute:
                        selected[key] = (value, monotonic() + 5.0)
                        accepted = True
                elif not binding.select_execute or (
                    (selection := selected.pop(key, None)) is not None
                    and selection[0] == value
                    and monotonic() <= selection[1]
                ):
                    check = await self._on_write(binding.point_id, value)
                    await self._store.update(binding.point_id, value)
                    accepted = True
            except (TypeError, ValueError, RuntimeError, PermissionError):
                _LOG.warning("IEC104 rejected control at %s", key, exc_info=True)
        await conn.send(
            [
                message._replace(
                    is_negative_confirm=not accepted,
                    cause=iec101.CommandResCause.ACTIVATION_CONFIRMATION,
                )
            ]
        )
        # 选择、仅转发、拒绝或没有同代安装凭证时都不能产生终止报文。
        if accepted and binding and binding.terminate and check is not None and await check():
            await conn.send(
                [
                    message._replace(
                        is_negative_confirm=False,
                        cause=iec101.CommandResCause.ACTIVATION_TERMINATION,
                    )
                ]
            )

    def _measurement_value(self, point_id: str) -> Scalar | None:
        sample = self._store.read(point_id)
        return None if sample.stale(datetime.now(UTC), self._read_stale_after_ms) else sample.value

    async def _report_changes(self) -> None:
        observed: dict[tuple[int, int], tuple[int, bool]] = {}
        while True:
            await asyncio.sleep(0.1)
            if not self._connections:
                continue
            for key, binding in self._monitor.items():
                sample = self._store.read(binding.point_id)
                stale = sample.stale(datetime.now(UTC), self._read_stale_after_ms)
                state = sample.version, stale
                if observed.get(key) == state:
                    continue
                message = _safe_measurement(
                    binding, None if stale else sample.value, iec101.DataResCause.SPONTANEOUS
                )
                for conn in tuple(self._connections):
                    if conn.is_enabled:
                        try:
                            await conn.send([message])
                        except Exception:
                            _LOG.exception("IEC104 spontaneous send failed")
                observed[key] = state
