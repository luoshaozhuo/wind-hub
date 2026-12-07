"""有序算子组合与统一输入、输出合法性门禁。"""

from __future__ import annotations

import math

from energy_manager.domain.services.filters import SignalError
from energy_manager.domain.services.signal_processing.contracts import (
    SignalOperator,
    SignalValue,
)


class SignalPipeline:
    """按固定顺序执行同维度算子，拒绝非法结果。"""

    def __init__(self, operators: tuple[SignalOperator, ...]) -> None:
        self._operators = operators

    def apply(self, sample: SignalValue) -> SignalValue:
        if (
            not math.isfinite(sample.value)
            or not math.isfinite(sample.source_timestamp)
            or not sample.unit
        ):
            raise SignalError("invalid signal or unit")
        result = sample
        for operator in self._operators:
            next_result = operator.apply(result)
            if (
                next_result.unit != sample.unit
                or next_result.source_timestamp != sample.source_timestamp
                or not math.isfinite(next_result.value)
            ):
                raise SignalError("operator violated signal contract")
            result = next_result
        return result

    def reset(self) -> None:
        for operator in self._operators:
            operator.reset()
