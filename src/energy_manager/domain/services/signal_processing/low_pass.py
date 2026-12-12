"""保留真实源时标的一阶低通滤波算子。"""

from __future__ import annotations

from energy_manager.domain.services.filters import FirstOrderFilter, SignalError
from energy_manager.domain.services.signal_processing.contracts import SignalValue


class LowPassOperator:
    """一阶低通，重复时标幂等，倒退时标拒绝。"""

    def __init__(self, time_constant_s: float) -> None:
        self._filter = FirstOrderFilter(time_constant_s)
        self._raw: SignalValue | None = None

    def apply(self, sample: SignalValue) -> SignalValue:
        previous = self._filter.state
        if previous is not None and sample.source_timestamp == previous.source_timestamp:
            if (
                self._raw is None
                or sample.value != self._raw.value
                or sample.unit != self._raw.unit
            ):
                raise SignalError("conflicting sample at duplicate timestamp")
            return SignalValue(previous.value, sample.source_timestamp, sample.unit)
        if self._raw is not None and sample.unit != self._raw.unit:
            raise SignalError("low-pass input unit changed")
        result = self._filter.update(sample.value, sample.source_timestamp)
        self._raw = sample
        return SignalValue(result.value, result.source_timestamp, sample.unit)

    def reset(self) -> None:
        self._filter.reset()
        self._raw = None
