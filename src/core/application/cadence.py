"""启动时只对齐一次，运行节拍仍由单调时钟驱动。"""


def first_tick_delay(
    utc_ns: int, interval: float, *, sampling: bool, offset_ns: int | None = None
) -> float:
    """10 Hz 保留四分之一周期基准，再叠加计划内设备的冻结偏移。"""
    period = round(interval * 1_000_000_000)
    if period <= 0:
        return 0.0
    if period > 100_000_000 or 1_000_000_000 % period:
        if sampling and offset_ns is not None:
            return (offset_ns - utc_ns) % period / 1_000_000_000
        return 0.0
    # 仅选择首次唤醒相位。保持采样间隔、单调时钟槽边界和实际协议时标。
    phase = 0
    if sampling:
        phase = period // 4 if period == 100_000_000 else period // 10
    return (phase + (offset_ns or 0) - utc_ns) % period / 1_000_000_000
