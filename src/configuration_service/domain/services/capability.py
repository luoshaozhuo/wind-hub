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
