"""校验额定区间与视在容量的可行性，不执行控制分配。"""

import math


def finite(value: float, label: str, *, positive: bool = False) -> None:
    if not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"invalid EnergyManager {label}")


def validate_capability(kind: str, policy: str, values: dict[str, float]) -> None:
    if kind not in (
        "ENERGY_CAPABILITY_GUARANTEED_RECTANGLE",
        "ENERGY_CAPABILITY_APPARENT_CIRCLE",
    ):
        raise ValueError("unsupported EnergyManager physical capability")
    if policy not in (
        "ENERGY_CAPABILITY_POLICY_GUARANTEED_RECTANGLE",
        "ENERGY_CAPABILITY_POLICY_ACTIVE_PRIORITY",
        "ENERGY_CAPABILITY_POLICY_REACTIVE_PRIORITY",
        "ENERGY_CAPABILITY_POLICY_RESERVED_CAPACITY",
    ):
        raise ValueError("unsupported capability projection policy")
    if kind == "ENERGY_CAPABILITY_GUARANTEED_RECTANGLE":
        if policy != "ENERGY_CAPABILITY_POLICY_GUARANTEED_RECTANGLE":
            raise ValueError("rectangle requires manufacturer guarantee policy")
        if "s_max_kva" in values:
            raise ValueError("rectangular capability must not silently use circular limit")
    elif "s_max_kva" not in values:
        raise ValueError("circular physical model requires verified apparent capacity")
    for name in ("p_min_kw", "p_max_kw", "q_min_kvar", "q_max_kvar", "filter_p_s", "filter_q_s"):
        finite(values[name], name)
    if values["p_min_kw"] > values["p_max_kw"] or values["q_min_kvar"] > values["q_max_kvar"]:
        raise ValueError("inverted physical capability interval")
    if values["filter_p_s"] < 0 or values["filter_q_s"] < 0:
        raise ValueError("negative device filter time")
    for name in ("s_max_kva", "p_rated_kw", "q_rated_kvar"):
        if name in values:
            finite(values[name], name, positive=True)
    for name in ("p_reserve_kw", "q_reserve_kvar", "ramp_p_kw_s", "ramp_q_kvar_s"):
        if name in values:
            finite(values[name], name)
            if values[name] < 0:
                raise ValueError(f"negative {name}")
    for name in ("p_fixed_kw", "q_fixed_kvar"):
        if name in values:
            finite(values[name], name)
    if kind == "ENERGY_CAPABILITY_APPARENT_CIRCLE":
        # 优先通道保留完整区间，另一通道至少要有一个可行点。
        p_near = max(0.0, values["p_min_kw"], -values["p_max_kw"])
        q_near = max(0.0, values["q_min_kvar"], -values["q_max_kvar"])
        if policy == "ENERGY_CAPABILITY_POLICY_ACTIVE_PRIORITY":
            p_required, q_required = max(abs(values["p_min_kw"]), abs(values["p_max_kw"])), q_near
        elif policy == "ENERGY_CAPABILITY_POLICY_REACTIVE_PRIORITY":
            p_required, q_required = (
                p_near,
                max(abs(values["q_min_kvar"]), abs(values["q_max_kvar"])),
            )
        elif policy == "ENERGY_CAPABILITY_POLICY_RESERVED_CAPACITY":
            if "p_reserve_kw" not in values or "q_reserve_kvar" not in values:
                raise ValueError("reservation requires both P and Q")
            p_required, q_required = values["p_reserve_kw"], values["q_reserve_kvar"]
            if p_required < p_near or q_required < q_near:
                raise ValueError("reservation does not intersect physical intervals")
        else:
            raise ValueError("circle requires a compatible projection policy")
        if math.hypot(p_required, q_required) > values["s_max_kva"]:
            raise ValueError("joint projection exceeds apparent capacity")


def power_model(
    model: str | None, dtype: str, knots: list[tuple[float, float]], pv: dict[str, float]
) -> None:
    if model == "wind":
        if dtype != "TURBINE":
            raise ValueError("wind model assigned to nonwind device")
        if len(knots) < 2:
            raise ValueError("wind power curve has too few knots")
        speed = -math.inf
        for wind, power in knots:
            finite(wind, "wind speed")
            finite(power, "wind power")
            if wind < 0 or wind <= speed or power < 0:
                raise ValueError("wind knots must be increasing and nonnegative")
            speed = wind
    elif model == "photovoltaic":
        if dtype != "PHOTOVOLTAIC":
            raise ValueError("photovoltaic model assigned to non-PV device")
        for name in ("p_reference_kw", "irradiance_reference_w_m2", "p_ac_limit_kw"):
            finite(pv[name], name, positive=True)
        for name in (
            "temperature_reference_c",
            "temperature_coefficient_per_c",
            "temperature_min_c",
            "temperature_max_c",
        ):
            finite(pv[name], name)
        if not pv["temperature_min_c"] < pv["temperature_max_c"] or not (
            pv["temperature_min_c"] <= pv["temperature_reference_c"] <= pv["temperature_max_c"]
        ):
            raise ValueError("invalid photovoltaic model temperature domain")
    elif model is not None:
        raise ValueError("unknown EnergyManager theoretical power model")


def command_options(
    channel: str,
    policy: str,
    present: bool,
    semantic: str,
    location: str,
    scale: float | None,
    offset: float | None,
) -> None:
    if policy not in {"participate", "free", "fixed", "read_only"}:
        raise ValueError("unknown EnergyManager dispatch policy")
    if policy == "read_only":
        if present:
            raise ValueError("read-only channel must not have write command options")
        return
    if not present:
        raise ValueError("writable channel lacks command semantics")
    if semantic != "tracking" and not (semantic == "limit" and channel == "p"):
        raise ValueError("unsupported P/Q command semantics")
    if location not in {"terminal", "pcc"}:
        raise ValueError("unverified command measurement location")
    if (scale is None) != (offset is None):
        raise ValueError("command measurement transformation incomplete")
    if scale is not None and offset is not None:
        finite(scale, "measurement_scale")
        finite(offset, "measurement_offset")
        if scale == 0:
            raise ValueError("zero measurement transformation scale")
