"""配置发布与控制端共用的内部一次调频参数约束。"""

import math

from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em


def validate_frequency_options(item: cfg.EnergyControlModeOptions) -> None:
    """额定频率及调差增益必须由运行配置显式提供。"""
    internal = (
        item.mode == em.CONTROL_MODE_PFR and item.target_source == cfg.ENERGY_TARGET_SOURCE_INTERNAL
    )
    specified = item.HasField("internal_reference_frequency_hz") or item.HasField(
        "internal_droop_kw_per_hz"
    )
    if not internal:
        if specified:
            raise ValueError("frequency parameters require internal PFR")
        return
    if not item.enabled and not specified:
        return
    if (
        item.target_kind != "increment"
        or not all(
            math.isfinite(x) and x > 0
            for x in (item.internal_reference_frequency_hz, item.internal_droop_kw_per_hz)
        )
        or not 0
        <= item.filter.deadband
        <= item.filter.release_threshold
        < item.filter.activation_threshold
    ):
        raise ValueError("invalid internal PFR reference, gain or deadband")
