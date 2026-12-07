"""信号值对象及单一算子协议。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SignalValue:
    """单一通道同单位的有效标量；保留真实源时标。"""

    value: float
    source_timestamp: float
    unit: str


class SignalOperator(Protocol):
    """不改变时间戳与信号单位的领域算子契约。"""

    def apply(self, sample: SignalValue) -> SignalValue:
        """处理一个有效信号。"""
        ...

    def reset(self) -> None:
        """清空当前实例的历史状态。"""
        ...
