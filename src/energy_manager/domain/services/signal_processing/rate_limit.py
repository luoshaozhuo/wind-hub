"""按真实源时间差限制信号变化率。"""

from __future__ import annotations

import math

from energy_manager.domain.services.filters import SignalError
from energy_manager.domain.services.signal_processing.contracts import SignalValue


class RateLimitOperator:
    """基于有效递增源时标的变化率限制。"""

    def __init__(self, max_rate_per_s: float) -> None:
        if not math.isfinite(max_rate_per_s) or max_rate_per_s <= 0:
            raise SignalError("invalid rate bound")
        self._rate = max_rate_per_s
        self._previous: SignalValue | None = None
        self._last_input: SignalValue | None = None

    def apply(self, sample: SignalValue) -> SignalValue:
        previous = self._previous
        if previous is None:
            self._previous = sample
            self._last_input = sample
            return sample
        elapsed = sample.source_timestamp - previous.source_timestamp
        if elapsed < 0 or sample.unit != previous.unit:
            raise SignalError("backward signal time or unit change")
        if elapsed == 0:
            if (
                self._last_input is None
                or sample.value != self._last_input.value
            ):
                raise SignalError("duplicate timestamp with conflicting value")
            return previous
        allowed = self._rate * elapsed
        if not math.isfinite(allowed):
            raise SignalError("rate calculation overflow")
        value = min(
            previous.value + allowed,
            max(previous.value - allowed, sample.value),
        )
        result = SignalValue(value, sample.source_timestamp, sample.unit)
        self._previous = result
        self._last_input = sample
        return result

    def reset(self) -> None:
        self._previous = None
        self._last_input = None
