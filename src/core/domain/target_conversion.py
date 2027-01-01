"""冻结映射允许的目标变量单位和类型转换。"""

from math import isfinite, pi

Scalar = float | int | bool | str


def target_value(value: Scalar, conversion: str, unit: str | None) -> Scalar:
    """在 Delivery 选值之后执行目标映射显式指定的格式转换。"""
    if not conversion:
        return value
    if conversion == "int01_to_bool":
        if type(value) is not int or value not in (0, 1):
            raise ValueError("int01_to_bool requires integer 0 or 1")
        return bool(value)
    if conversion == "rad_s_to_rpm":
        if (
            unit != "radian_per_second"
            or isinstance(value, bool)
            or not isinstance(value, int | float)
            or not isfinite(value)
        ):
            raise ValueError("expected finite generator speed in rad/s")
        return float(value) * (30.0 / pi)
    if conversion in {"w_to_kw", "var_to_kvar"}:
        if conversion == "w_to_kw" and unit not in {None, "watt", "W"}:
            raise ValueError("w_to_kw requires a watt business point")
        if conversion == "var_to_kvar" and unit not in {None, "var"}:
            raise ValueError("var_to_kvar requires a var business point")
        if isinstance(value, bool) or not isinstance(value, int | float) or not isfinite(value):
            raise ValueError(f"{conversion} requires a finite power measurement")
        return value / 1000.0
    raise ValueError(f"unsupported target conversion: {conversion}")
