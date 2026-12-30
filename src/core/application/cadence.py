"""启动时只对齐一次，运行节拍仍由单调时钟驱动。"""


def first_tick_delay(utc_ns: int, interval: float, *, sampling: bool) -> float:
    """10 Hz 轮询在周期四分之一处启动，为模型步和串行回写预留时间。"""
    period = round(interval * 1_000_000_000)
    if not 0 < period <= 100_000_000 or 1_000_000_000 % period:
        return 0.0
    # 仅选择首次唤醒相位。保持采样间隔、单调时钟槽边界和实际协议时标。
    phase = 0
    if sampling:
        phase = period // 4 if period == 100_000_000 else period // 10
    return (phase - utc_ns) % period / 1_000_000_000
