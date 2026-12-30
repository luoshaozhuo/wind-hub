"""业务侧只提交只读值，不导入消息驱动或持久化适配器。"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import Any, Protocol


class Receiver(Protocol):
    devices: tuple[str, ...]
    axes: dict[str, int]
    points: dict[str, int]

    def submit(self, start: int, values: tuple[Any, ...], rid: int | None = None) -> None: ...


ERRORS: Counter[str] = Counter()
_current: Receiver | None = None


def bind(receiver: Receiver | None) -> None:
    global _current
    _current = receiver


def enabled() -> bool:
    return _current is not None


def capture(build: Callable[[Receiver], None]) -> None:
    """快照提取异常同样不能穿透业务调用栈。"""
    receiver = _current
    if receiver is not None:
        try:
            build(receiver)
        except Exception as exc:
            ERRORS[type(exc).__name__] += 1
