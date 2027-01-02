"""One-device Modbus TCP Server backed by the authoritative Gateway variable store."""

from __future__ import annotations

import asyncio
import logging
import struct
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from pymodbus.constants import ExcCodes
from pymodbus.simulator import DataType, SimData, SimDevice
from pymodbus.simulator.simutils import SimUtils

from industrial_gateway.application.forwarding import control_deadline
from industrial_gateway.application.simulation import SimulationInputRejectedError
from industrial_gateway.application.variable_store import (
    Scalar,
    VariableStore,
    validate_value,
)
from industrial_gateway.infrastructure.adapters.inbound.modbus.access import (
    GatewayTcpServer,
    request_bit_span,
)
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import (
    RegisterMapping,
    decode_registers,
    encode_registers,
)

logger = logging.getLogger(__name__)
_AREAS = {"coil": 0, "discrete_input": 1, "holding": 2, "input": 3}
_FUNCTION_AREAS = {
    1: "coil",
    2: "discrete_input",
    3: "holding",
    4: "input",
    5: "coil",
    6: "holding",
    15: "coil",
    16: "holding",
}
_WRITES = frozenset({5, 6, 15, 16})
WriteCallback = Callable[[str, Scalar], Awaitable[None]]


class DeviceModbusServer:
    """One listener, one Device, one Unit ID; no fallback multi-drop mapping."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        unit_id: int,
        mappings: tuple[RegisterMapping, ...],
        store: VariableStore,
        on_write: WriteCallback | None = None,
        allowed_writes: frozenset[str] | None = None,
        control_timeout_ms: int | None = None,
        forward_to_commander: bool = False,
        read_stale_after_ms: int | None = None,
    ) -> None:
        if not 1 <= unit_id <= 247:
            raise ValueError("Modbus Unit ID out of range")
        if control_timeout_ms is not None and control_timeout_ms <= 0:
            raise ValueError("invalid Modbus control timeout")
        if read_stale_after_ms is not None and (
            type(read_stale_after_ms) is not int or read_stale_after_ms <= 0
        ):
            raise ValueError("invalid Modbus freshness interval")
        self._read_stale_after_ms = read_stale_after_ms
        self._control_timeout_ms = control_timeout_ms
        self._forward_to_commander = forward_to_commander
        self._unit_id = unit_id
        self._host = host
        self._port = port
        self._server: GatewayTcpServer | None = None
        self.required_sources: frozenset[str] = frozenset()
        self.on_rejection: Callable[[str], None] | None = None
        self._on_write = on_write
        self._allowed_writes = allowed_writes
        self._store = store
        self._by_area = {
            area: sorted((m for m in mappings if m.area == area), key=lambda m: m.address)
            for area in _AREAS
        }
        # 只为同序、连续的大端浮点区建立列索引。稀疏地址、混合类型继续逐项校验。
        self._float_blocks = {
            area: (
                group[0].address,
                len(group),
                store.float_bytes_reader(tuple(m.point_id for m in group)),
            )
            for area, group in self._by_area.items()
            if area in {"holding", "input"}
            and group
            and all(
                m.data_type == "float32"
                and m.count == 2
                and m.word_order == "big_endian"
                and m.address == group[0].address + 2 * i
                for i, m in enumerate(group)
            )
        }
        blocks: list[list[SimData]] = [[], [], [], []]
        # 底层模拟器只需地址覆盖，实际读写仍由原始变量映射校验。
        for area, (base, size, _) in self._float_blocks.items():
            blocks[_AREAS[area]].append(
                SimData(
                    address=base,
                    count=2 * size,
                    values=0,
                    datatype=DataType.REGISTERS,
                    readonly=area == "input",
                )
            )
        for mapping in mappings:
            if mapping.area in self._float_blocks:
                continue
            is_bit = mapping.area in {"coil", "discrete_input"}
            blocks[_AREAS[mapping.area]].append(
                SimData(
                    address=mapping.address,
                    count=mapping.count,
                    values=False if is_bit else 0,
                    datatype=DataType.BITS if is_bit else DataType.REGISTERS,
                    readonly=mapping.area in {"input", "discrete_input"},
                )
            )
        for index, group in enumerate(blocks):
            if not group:
                bit_area = index < 2
                group.append(
                    SimData(
                        address=0,
                        values=False if bit_area else 0,
                        datatype=DataType.BITS if bit_area else DataType.INVALID,
                    )
                )
        self._device = SimDevice(
            id=unit_id,
            simdata=(blocks[0], blocks[1], blocks[2], blocks[3]),
            action=self._handle_access,
        )
        self._access_lock = asyncio.Lock()

    def _read_registers(self, unit: int, function: int, address: int, count: int) -> bytes | None:
        """连续浮点读沿用设备帧绝对期限，其他情况交给通用协议处理。"""
        if (
            not self._store.source_available()
            or unit != self._unit_id
            or self.required_sources
            or not 1 <= count <= 125
            or count % 2
        ):
            return None
        block = self._float_blocks.get(_FUNCTION_AREAS[function])
        if block is None:
            return None
        base, size, read = block
        delta = address - base
        if delta < 0 or delta % 2 or delta + count > size * 2:
            return None
        try:
            return read(delta // 2, (delta + count) // 2)
        except (OverflowError, struct.error):
            return None

    def _reject(
        self, function: int, address: int, count: int, reason: str, code: ExcCodes
    ) -> ExcCodes:
        """在应用层捕获之前记录拒绝原因，保留原 Modbus 异常码。"""
        if self.on_rejection is not None:
            self.on_rejection(
                f"write rejected fc={function} address={address} count={count} "
                f"reason={reason} exception={int(code)}"
            )
        return code

    async def _handle_access(
        self,
        function_code: int,
        start_address: int,
        address: int,
        count: int,
        current_registers: list[int],
        set_values: list[int] | list[bool] | None,
    ) -> ExcCodes | None:
        if function_code not in _FUNCTION_AREAS:
            return ExcCodes.ILLEGAL_FUNCTION
        # FC05/FC06 perform a post-write echo read through the same action with
        # set_values=None, so the operation kind follows the payload presence,
        # never the function code alone.
        area = _FUNCTION_AREAS[function_code]
        is_write = function_code in _WRITES and set_values is not None
        if not self._store.source_available():
            return ExcCodes.DEVICE_FAILURE
        is_bit = area in {"coil", "discrete_input"}
        if is_write:
            assert set_values is not None
            span = len(set_values)
            begin, end = address, address + span
        elif is_bit:
            requested = request_bit_span()
            begin, end = (
                (requested[0], requested[0] + requested[1])
                if requested is not None
                else ((address // 16) * 16, (address // 16 + count) * 16)
            )
        else:
            begin, end = address, address + count

        relevant = [
            mapping
            for mapping in self._by_area[area]
            if mapping.address < end and mapping.address + mapping.count > begin
        ]
        if not relevant:
            if not is_write:
                return ExcCodes.ILLEGAL_ADDRESS
            return self._reject(function_code, address, span, "address", ExcCodes.ILLEGAL_ADDRESS)

        if is_write:
            # Accept complete writes, never partial logical values.
            writes = set_values
            assert writes is not None
            cursor = begin
            decoded: list[tuple[str, bool | int | float]] = []
            for mapping in relevant:
                if mapping.address != cursor:
                    return self._reject(
                        function_code, address, span, "partial", ExcCodes.ILLEGAL_ADDRESS
                    )
                offset = mapping.address - address
                raw_values = writes[offset : offset + mapping.count]
                try:
                    value = decode_registers(
                        mapping,
                        [int(item) for item in raw_values],
                    )
                    validate_value(mapping.data_type, value)
                except (TypeError, ValueError):
                    return self._reject(
                        function_code, address, span, "decode", ExcCodes.ILLEGAL_VALUE
                    )
                if not isinstance(value, bool | int | float):
                    return self._reject(
                        function_code, address, span, "type", ExcCodes.ILLEGAL_VALUE
                    )
                decoded.append((mapping.point_id, value))
                cursor += mapping.count
            if cursor != end:
                return self._reject(
                    function_code, address, span, "partial", ExcCodes.ILLEGAL_ADDRESS
                )
            if self._allowed_writes is not None and any(
                variable_id not in self._allowed_writes for variable_id, _ in decoded
            ):
                return self._reject(
                    function_code, address, span, "permission", ExcCodes.ILLEGAL_ADDRESS
                )
            owner = self._server
            deadline = control_deadline.get()
            loop = asyncio.get_running_loop()
            if deadline is not None and loop.time() >= deadline:
                return self._reject(
                    function_code, address, span, "expired", ExcCodes.DEVICE_FAILURE
                )
            try:
                async with asyncio.timeout_at(deadline):
                    await self._access_lock.acquire()
            except TimeoutError:
                return self._reject(
                    function_code, address, span, "lock_timeout", ExcCodes.DEVICE_FAILURE
                )
            try:
                for variable_id, value in decoded:
                    if deadline is not None and loop.time() >= deadline:
                        return self._reject(
                            function_code, address, span, "expired", ExcCodes.DEVICE_FAILURE
                        )
                    if owner is None or self._server is not owner or not owner.accepting():
                        return self._reject(
                            function_code, address, span, "listener", ExcCodes.DEVICE_FAILURE
                        )
                    if self._on_write is not None:
                        try:
                            await self._on_write(variable_id, value)
                        except SimulationInputRejectedError as exc:
                            # 只对单逻辑点明确拒绝。多点帧可能已有部分提交。
                            logger.warning("DG rejected input %s: %s", variable_id, exc)
                            if len(decoded) == 1:
                                return ExcCodes.ILLEGAL_VALUE
                            return ExcCodes.DEVICE_FAILURE
                        except Exception:
                            logger.exception("Modbus control event capture failed")
                            return ExcCodes.DEVICE_FAILURE
                    try:
                        await self._store.update(variable_id, value)
                    except (KeyError, ValueError, TypeError):
                        return ExcCodes.ILLEGAL_VALUE
            finally:
                self._access_lock.release()
            return None

        if not is_bit:
            cursor = begin
            for mapping in relevant:
                if mapping.address != cursor:
                    return ExcCodes.ILLEGAL_ADDRESS
                cursor += mapping.count
            if cursor != end:
                return ExcCodes.ILLEGAL_ADDRESS
        # pymodbus 传入整块寄存器。稀疏点表可能跨数万地址，只暂存请求片段，完整编码后一次更新。
        first = address // 16 if is_bit else address
        offset = first - start_address
        if offset < 0 or offset + count > len(current_registers):
            return ExcCodes.ILLEGAL_ADDRESS
        updated = current_registers[offset : offset + count]
        bits = SimUtils.registersToBits(updated) if is_bit else None
        # G2 的输入寄存器按请求从快照编码。写应答、回显和未完整编码的块不算读取。
        read_at = datetime.now(UTC)
        for mapping in relevant:
            snapshot = self._store.read(mapping.point_id)
            # 未接收、时间倒退或过期不能用数值零冒充实测。
            if snapshot.expires_at is None and mapping.point_id in self.required_sources:
                return ExcCodes.DEVICE_FAILURE
            if snapshot.stale(read_at, self._read_stale_after_ms):
                return ExcCodes.DEVICE_FAILURE
            stored: bool | int | float | str | bytes | None = snapshot.value
            if stored is None:
                stored = False if is_bit else 0
            elif not isinstance(stored, bool | int | float):
                return ExcCodes.DEVICE_FAILURE
            try:
                words = encode_registers(mapping, stored)
            except (TypeError, ValueError, OverflowError):
                return ExcCodes.DEVICE_FAILURE
            if bits is not None:
                index = mapping.address - first * 16
                if not 0 <= index < len(bits):
                    return ExcCodes.ILLEGAL_ADDRESS
                bits[index] = bool(words[0])
            else:
                index = mapping.address - first
                updated[index : index + mapping.count] = words
        current_registers[offset : offset + count] = (
            SimUtils.bitsToRegisters(bits) if bits is not None else updated
        )
        return None

    @property
    def is_serving(self) -> bool:
        """Report the actual pymodbus listener state without opening a connection."""
        server = self._server
        return (
            server is not None
            and server.accepting()
            and server.transport is not None
            and not server.serving.done()
        )

    async def start(self) -> None:
        """Bind and start a real pymodbus TCP listener."""
        if self._server is not None:
            raise RuntimeError("Modbus listener already running")
        server = GatewayTcpServer(
            [self._device],
            address=(self._host, self._port),
            broadcast_enable=False,
            ignore_missing_devices=False,
        )
        if (
            self._float_blocks
            and self._read_stale_after_ms is None
            and self._allowed_writes == frozenset()
        ):
            server.read_registers = self._read_registers
        self._server = server
        try:
            if self._control_timeout_ms is not None:
                if self._forward_to_commander:
                    server.write_budget = self._control_timeout_ms / 1000
                server.arm(self._control_timeout_ms)
            await server.serve_forever(background=True)
        except BaseException:
            # Retain ownership if shutdown itself fails; a recovery attempt must
            # not create a replacement listener before this one is released.
            await self.stop()
            raise

    async def stop(self) -> None:
        """Release the owned listener before reporting STOPPED."""
        server = self._server
        if server is None:
            return
        server.retire()
        release_listener: Callable[[], Awaitable[None]] = server.shutdown
        await release_listener()
        self._server = None
