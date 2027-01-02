"""Single-authority Gateway variable state, independent of Protocol Server lifetime."""

from __future__ import annotations

import math
import struct
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast

Scalar = bool | int | float | str | bytes

_FLOAT32_MAX = 3.4028234663852886e38
_INTEGER_RANGES = {
    "int8": (-(1 << 7), (1 << 7) - 1),
    "uint8": (0, (1 << 8) - 1),
    "int16": (-(1 << 15), (1 << 15) - 1),
    "uint16": (0, (1 << 16) - 1),
    "int32": (-(1 << 31), (1 << 31) - 1),
    "uint32": (0, (1 << 32) - 1),
    "int64": (-(1 << 63), (1 << 63) - 1),
    "uint64": (0, (1 << 64) - 1),
}


@dataclass(frozen=True, slots=True)
class VariableSnapshot:
    variable_id: str
    value: Scalar | None
    version: int
    updated_at: datetime | None

    expires_at: datetime | None = None

    def stale(self, now: datetime, limit_ms: int | None) -> bool:
        """仅按最后一次实际更新判定，未收到、时钟倒退或到期均失效。"""
        if self.expires_at is not None and (
            now >= self.expires_at or self.updated_at is None or now < self.updated_at
        ):
            return True
        return limit_ms is not None and (
            self.updated_at is None
            or not 0 <= (now - self.updated_at).total_seconds() * 1000 < limit_ms
        )


@dataclass(frozen=True, slots=True)
class UpdateResult:
    variable_id: str
    success: bool
    error_code: str = ""
    message: str = ""


def validate_value(data_type: str, value: Scalar) -> None:
    """Validate before publication so a successful update remains encodable."""
    # 范围内的有限浮点数无需试编码。边界值仍按原来的舍入规则校验。
    if type(value) is float and data_type == "float32" and abs(value) <= _FLOAT32_MAX:
        return
    if data_type == "bool":
        if type(value) is not bool:
            raise TypeError("bool requires a boolean value")
    elif data_type in _INTEGER_RANGES:
        lower, upper = _INTEGER_RANGES[data_type]
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError(f"{data_type} value out of range or not integer")
    elif data_type in {"float32", "float64"}:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError(f"{data_type} requires a finite number")
        try:
            finite = math.isfinite(value)
        except OverflowError as exc:
            raise ValueError(f"{data_type} value out of range") from exc
        if not finite:
            raise ValueError(f"{data_type} requires a finite number")
        if data_type == "float32":
            try:
                struct.pack(">f", value)
            except (OverflowError, struct.error) as exc:
                raise ValueError("float32 out of range") from exc
    elif data_type in {"str", "string"}:
        if type(value) is not str:
            raise TypeError("string requires str")
    elif data_type == "bytes":
        if type(value) is not bytes:
            raise TypeError("bytes requires bytes")
    else:
        raise ValueError(f"unsupported Gateway data type: {data_type}")


@dataclass(slots=True)
class _Slot:
    """事件循环独占可变槽。读者只持有当前版本的不可变快照。"""

    data_type: str
    success: UpdateResult
    value: Scalar | None = None
    version: int = 0
    updated_at: datetime | None = None
    expires_at: datetime | None = None
    cached: VariableSnapshot | None = None

    def publish(self, value: Scalar, stamp: datetime, expiry: datetime | None = None) -> None:
        self.value = value
        self.version += 1
        self.updated_at = stamp
        self.expires_at = expiry
        self.cached = None

    def snapshot(self) -> VariableSnapshot:
        if self.cached is None:
            self.cached = VariableSnapshot(
                self.success.variable_id, self.value, self.version, self.updated_at, self.expires_at
            )
        return self.cached


class VariableStore:
    """同一事件循环内同步发布，整批独立判定各点，失败不撤销已成功的点。"""

    def __init__(self, types: dict[str, str], *, revision: str = "") -> None:
        self.revision = revision
        self._float_frame: tuple[tuple[float, ...], datetime, datetime] | None = None
        self._names: tuple[str, ...] = ()
        self._columns: tuple[_Slot, ...] = ()
        self.source_deadlines: dict[str, datetime] = {}
        self._slots = {name: _Slot(kind, UpdateResult(name, True)) for name, kind in types.items()}

    def seed_from(self, previous: VariableStore) -> None:
        """仅迁移类型兼容的值，不共享可变槽。"""
        self._float_frame = None
        for name, slot in self._slots.items():
            old = previous._slots.get(name)
            if old is None or old.value is None or old.updated_at is None:
                continue
            try:
                validate_value(slot.data_type, old.value)
            except (TypeError, ValueError):
                continue
            slot.publish(old.value, old.updated_at, old.expires_at)
            slot.version = old.version

    def _slot(self, variable_id: str) -> _Slot:
        slot = self._slots.get(variable_id)
        if slot is None:
            raise KeyError(f"unknown variable: {variable_id}")
        return slot

    def source_available(self) -> bool:
        """独立的来源水位，协议写入不能使测量续鲜。"""
        now = datetime.now(UTC)
        return not self.source_deadlines or any(now < end for end in self.source_deadlines.values())

    def invalidate(self, name: str, now: datetime) -> None:
        self._float_frame = None
        slot = self._slot(name)
        if slot.expires_at is not None and slot.expires_at > now:
            slot.expires_at = now
            slot.cached = None

    def read(self, variable_id: str) -> VariableSnapshot:
        return self._slot(variable_id).snapshot()

    def float_bytes_reader(self, names: tuple[str, ...]) -> Callable[[int, int], bytes | None]:
        """绑定槽位而非数值，每次读取仍检查当前值和外部时效约束。"""
        slots = tuple(self._slots.get(name) for name in names)

        # 以布局元组的对象身份识别换列，连续分段请求只比较一次列序。
        layout: tuple[str, ...] | None = None
        aligned = False
        pack = struct.Struct(f">{len(names)}f").pack
        cached: tuple[float, ...] | None = None
        data = b""

        def read(begin: int, end: int) -> bytes | None:
            now = datetime.now(UTC)
            frame = self._float_frame
            nonlocal layout, aligned, cached, data
            if layout is not self._names:
                layout = self._names
                aligned = names == layout
            if frame is not None and aligned:
                row, stamp, expiry = frame
                if not stamp <= now < expiry:
                    return None
                if cached is not row:
                    data = pack(*row)
                    cached = row
                return data[4 * begin : 4 * end]
            values: list[float] = []
            for slot in slots[begin:end]:
                if (
                    slot is None
                    or type(slot.value) is not float
                    or (
                        slot.expires_at is not None
                        and (
                            slot.updated_at is None or not slot.updated_at <= now < slot.expires_at
                        )
                    )
                ):
                    return None
                values.append(slot.value)
            return struct.pack(f">{len(values)}f", *values)

        return read

    def expire_columns(self, now: datetime) -> None:
        self._float_frame = None
        for slot in self._columns:
            if slot.expires_at is not None and slot.expires_at > now:
                slot.expires_at = now
                slot.cached = None

    def accept_columns(
        self,
        names: tuple[str, ...],
        values: tuple[Scalar, ...],
        stamp: datetime,
        expiry: datetime,
        now: datetime,
    ) -> int:
        """同序设备帧复用已验证的槽位，换列时先解析整张表，单点坏值独立失效。"""
        if not names or len(names) != len(values) or not stamp <= now < expiry:
            raise ValueError("invalid DG columns")
        if names != self._names:
            if len(set(names)) != len(names):
                raise ValueError("duplicate DG column")
            columns = tuple(self._slot(name) for name in names)
            self._names = names
            self._columns = columns
        self._float_frame = None
        floats = True
        updated = 0
        for slot, value in zip(self._columns, values, strict=True):
            if slot.updated_at is not None and slot.updated_at >= stamp:
                continue
            if (
                type(value) is not float
                or slot.data_type != "float32"
                or not abs(value) <= _FLOAT32_MAX
            ):
                floats = False
                try:
                    validate_value(slot.data_type, value)
                except (TypeError, ValueError, OverflowError):
                    self.invalidate(slot.success.variable_id, now)
                    continue
            slot.value = value
            slot.updated_at = stamp
            slot.expires_at = expiry
            slot.version += 1
            slot.cached = None
            updated += 1
        # 仅整列同一时标且全部成功时共享不可变帧，混合质量仍逐槽读取。
        if floats and updated == len(names) and isinstance(values, tuple):
            self._float_frame = (cast(tuple[float, ...], values), stamp, expiry)
        return updated

    def accept_source(
        self, variable_id: str, value: Scalar, stamp: datetime, expiry: datetime, now: datetime
    ) -> bool:
        """只接受有效期内的新采样。重读不能续期。"""
        if not stamp <= now < expiry:
            return False
        slot = self._slot(variable_id)
        if slot.updated_at is not None and slot.updated_at >= stamp:
            return False
        validate_value(slot.data_type, value)
        self._float_frame = None
        slot.publish(value, stamp, expiry)
        return True

    async def update(self, variable_id: str, value: Scalar) -> VariableSnapshot:
        slot = self._slot(variable_id)
        validate_value(slot.data_type, value)
        if slot.expires_at is None:
            slot.publish(value, datetime.now(UTC))
        return slot.snapshot()

    def publish_batch(self, values: Sequence[tuple[str, Scalar | None]]) -> list[UpdateResult]:
        """仅供本地无来源变量批量更新，禁止覆盖已绑定的实时测量。"""
        stamp = datetime.now(UTC)
        results: list[UpdateResult] = []
        for name, value in values:
            if value is None:
                results.append(UpdateResult(name, False, "INVALID_VALUE", "missing scalar value"))
                continue
            slot = self._slots.get(name)
            if slot is None:
                results.append(
                    UpdateResult(name, False, "NOT_FOUND", repr(f"unknown variable: {name}"))
                )
                continue
            if slot.expires_at is not None:
                results.append(
                    UpdateResult(name, False, "SOURCE_BOUND", "Redis source owns variable")
                )
                continue
            # 高频浮点列直接检查可表示范围，边界舍入和异型值走完整校验。
            if type(value) is float and slot.data_type == "float32" and abs(value) <= _FLOAT32_MAX:
                slot.publish(value, stamp)
                results.append(slot.success)
                continue
            try:
                validate_value(slot.data_type, value)
            except (TypeError, ValueError) as exc:
                results.append(UpdateResult(name, False, "INVALID_VALUE", str(exc)))
            else:
                slot.publish(value, stamp)
                results.append(slot.success)
        return results

    async def update_many(self, values: list[tuple[str, Scalar]]) -> list[UpdateResult]:
        """按原顺序执行批量更新。"""
        return self.publish_batch(values)
