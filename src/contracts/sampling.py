"""从采集时标选择周期槽。过滤不依赖消费进度或接收时间。"""

from datetime import datetime

from contracts.ordered_values import micros


def selected_slot(at: datetime, interval_ms: int, multiplier: int) -> bool:
    """UTC 纪元的左闭右开槽。缺失的整槽不改变后续相位。"""
    if type(interval_ms) is not int or interval_ms <= 0:
        raise ValueError("采样周期必须为正整数")
    if type(multiplier) is not int or not 1 <= multiplier <= 2147483647:
        raise ValueError("采样周期倍数必须为正整数")
    return multiplier == 1 or micros(at) // (interval_ms * 1000) % multiplier == 0
