"""启动时只对齐一次，运行节拍仍由单调时钟驱动。"""


def first_tick_delay(utc_ns: int, interval: float, *, sampling: bool) -> float:
    """10 Hz 及以上整分周期共用 UTC 起点，采集留出十分之一周期供生产者发布。"""
    period = round(interval * 1_000_000_000)
    if not 0 < period <= 100_000_000 or 1_000_000_000 % period:
        return 0.0
    phase = period // 10 if sampling else 0
    return (phase - utc_ns) % period / 1_000_000_000
