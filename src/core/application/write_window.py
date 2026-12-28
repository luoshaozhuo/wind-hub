"""继承到驱动任务和 ADS 原生线程的单次发送期限。"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_check: ContextVar[Callable[[], bool] | None] = ContextVar("write_window", default=None)


@contextmanager
def write_window(check: Callable[[], bool]) -> Iterator[None]:
    """仅覆盖本次写调用，退出时恢复调用方上下文。"""
    token = _check.set(check)
    try:
        yield
    finally:
        _check.reset(token)


def may_send() -> bool:
    """原生交付前复核停止信号和绝对期限。"""
    check = _check.get()
    return check is None or check()
