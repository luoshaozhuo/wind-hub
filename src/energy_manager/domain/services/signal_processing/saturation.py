"""单信号数值饱和算子。"""

from __future__ import annotations

import math
from dataclasses import dataclass

from energy_manager.domain.services.filters import SignalError
from energy_manager.domain.services.signal_processing.contracts import SignalValue


@dataclass(frozen=True, slots=True)
class SaturationOperator:
    """目标或输出限幅；不负责全场功率平衡证明。"""

    lower: float
    upper: float

    def __post_init__(self) -> None:
        if (
            not all(math.isfinite(v) for v in (self.lower, self.upper))
            or self.lower > self.upper
        ):
            raise SignalError("invalid saturation bounds")

    def apply(self, sample: SignalValue) -> SignalValue:
        return SignalValue(
            min(self.upper, max(self.lower, sample.value)),
            sample.source_timestamp,
            sample.unit,
        )

    def reset(self) -> None:
        return None
