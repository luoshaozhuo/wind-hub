"""相对可信反馈量的死区算子。"""

from __future__ import annotations

import math
from dataclasses import dataclass

from energy_manager.domain.services.filters import SignalError
from energy_manager.domain.services.signal_processing.contracts import SignalValue


@dataclass(frozen=True, slots=True)
class DeadbandOperator:
    """相对已校验反馈的死区处理，输出明确的反馈值。"""

    feedback: float
    threshold: float

    def __post_init__(self) -> None:
        if (
            not all(math.isfinite(v) for v in (self.feedback, self.threshold))
            or self.threshold < 0
        ):
            raise SignalError("invalid deadband")

    def apply(self, sample: SignalValue) -> SignalValue:
        output = (
            self.feedback
            if abs(sample.value - self.feedback) <= self.threshold
            else sample.value
        )
        return SignalValue(output, sample.source_timestamp, sample.unit)

    def reset(self) -> None:
        return None
