"""Immutable domain values and strict scalar encoding rules."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

Scalar = bool | int | float | str | bytes


class GeneratorError(ValueError):
    """A configuration or runtime contract violation."""


@dataclass(frozen=True, slots=True)
class DataPoint:
    device_id: str
    point_id: str
    value: Scalar
    source_time: datetime


@dataclass(frozen=True, slots=True)
class DataBatch:
    source_id: str
    sequence: int
    produced_at: datetime
    points: tuple[DataPoint, ...]
    # 仅影响本批跨网关的投递顺序。同一网关的映射及分块顺序保持不变。
    updated_devices: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if not self.points:
            raise GeneratorError("empty batch")


@dataclass(frozen=True, slots=True)
class OutputTarget:
    gateway_id: str
    variable_id: str

    def __post_init__(self) -> None:
        if not self.gateway_id or not self.variable_id:
            raise GeneratorError("empty gateway or variable ID")


@dataclass(frozen=True, slots=True)
class OutputMapping:
    device_id: str
    point_id: str
    target: OutputTarget


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    target: OutputTarget
    state: str
    error_code: str = ""
    message: str = ""


_SCALAR_TYPES = {
    "bool": bool,
    "float64": float,
    "float32": float,
    "int8": int,
    "int16": int,
    "int32": int,
    "int64": int,
    "uint8": int,
    "uint16": int,
    "uint32": int,
    "uint64": int,
    "str": str,
    "bytes": bytes,
}

_SCALAR_BOUNDS = {
    "int8": (-(2**7), 2**7 - 1),
    "int16": (-(2**15), 2**15 - 1),
    "int32": (-(2**31), 2**31 - 1),
    "int64": (-(2**63), 2**63 - 1),
    "uint8": (0, 2**8 - 1),
    "uint16": (0, 2**16 - 1),
    "uint32": (0, 2**32 - 1),
    "uint64": (0, 2**64 - 1),
}


def validate_scalar(
    value: Scalar, data_type: str, minimum: float | None = None, maximum: float | None = None
) -> Scalar:
    """Validate without allowing bool to masquerade as int or non-finite floats."""
    if data_type not in _SCALAR_TYPES:
        raise GeneratorError(f"unsupported scalar type: {data_type}")
    expected = _SCALAR_TYPES[data_type]
    if expected is float:
        if type(value) not in (float, int) or not math.isfinite(float(value)):
            raise GeneratorError("non-finite or nonnumeric scalar")
        value = float(value)
    elif type(value) is not expected:
        raise GeneratorError(f"invalid value for {data_type}")
    if data_type.startswith("uint") and int(value) < 0:
        raise GeneratorError("negative unsigned value")
    if (
        data_type in _SCALAR_BOUNDS
        and not _SCALAR_BOUNDS[data_type][0] <= int(value) <= _SCALAR_BOUNDS[data_type][1]
    ):
        raise GeneratorError("integer outside scalar type range")
    if data_type == "float32" and abs(float(value)) > 3.4028234663852886e38:
        raise GeneratorError("float32 overflow")
    if minimum is not None and (not isinstance(value, int | float) or float(value) < minimum):
        raise GeneratorError("scalar below minimum")
    if maximum is not None and (not isinstance(value, int | float) or float(value) > maximum):
        raise GeneratorError("scalar above maximum")
    return value


@dataclass(frozen=True, slots=True)
class DeviceFrame:
    """单设备只读快照，固定点名跨周期共享，异步发送期间数值不可覆盖。"""

    source_id: str
    sequence: int
    produced_at: datetime
    device_id: str
    names: tuple[str, ...]
    values: tuple[Scalar, ...]
    updated_devices: frozenset[str]

    @property
    def points(self) -> tuple[DataPoint, ...]:
        """仅在通用映射或外部读取时展开。"""
        return tuple(
            DataPoint(self.device_id, k, v, self.produced_at)
            for k, v in zip(self.names, self.values, strict=True)
        )
