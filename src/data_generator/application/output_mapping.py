"""将物理设备输出投影到场景指定的测点编码。"""

import math
from collections.abc import Mapping

from data_generator.domain.model import GeneratorError, Scalar
from data_generator.domain.services.common import is_real_number


def encode_iec104_physical(value: Scalar, metadata: Mapping[str, object]) -> Scalar:
    """Encode SI model output using the point's native IEC104 measurement type."""
    scaled = metadata.get("iec104_scaled")
    floating = metadata.get("iec104_float")
    if scaled is not None or floating is not None:
        kind = "scaled" if scaled is not None else "floating"
        encoding = scaled if scaled is not None else floating
        if not isinstance(encoding, Mapping):
            raise GeneratorError(f"IEC104 {kind} measurement encoding is invalid")
        scale, offset = encoding.get("scale"), encoding.get("offset")
        if (
            not is_real_number(value)
            or not is_real_number(scale)
            or not is_real_number(offset)
            or not math.isfinite(value)
            or not math.isfinite(scale)
            or not math.isfinite(offset)
            or scale == 0
        ):
            raise GeneratorError(f"IEC104 {kind} measurement requires finite numeric encoding")
        raw = (value - offset) / scale
        if not math.isfinite(raw):
            raise GeneratorError(f"IEC104 {kind} measurement is not finite")
        if scaled is not None:
            if not -32768 <= raw <= 32767:
                raise GeneratorError("IEC104 scaled measurement outside signed 16-bit range")
            return round(raw)
        return raw
    if metadata.get("iec104_single") is True:
        if type(value) is bool:
            return value
        if type(value) is int and value in (0, 1):
            return bool(value)
        raise GeneratorError("IEC104 single-point measurement requires boolean state")
    return value


def dcems_work_mode(
    *, fault: bool, maintenance: bool, online: bool, running: bool, power: Scalar
) -> int:
    """由模拟机组状态投影厂商 workModes，停机滑行时的残余功率不能表示发电。"""
    if fault:
        return 96  # 故障
    if maintenance:
        return 64  # 维护
    if not online or not running:
        return 2  # 停机
    if not isinstance(power, float | int) or isinstance(power, bool) or not math.isfinite(power):
        raise GeneratorError("invalid active power for turbine mode")
    return 32 if power > 0 else 4  # 正常发电或待机
