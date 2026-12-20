"""同一进程内的请求幂等与提交顺序。只缓存已成功提交的响应。"""

from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

_MAX_REPLAY_CACHE = 1024


@dataclass(frozen=True, slots=True)
class Change:
    table: str
    action: str
    keys: dict[str, object]
    values: dict[str, object]


def apply_changes(
    cache: OrderedDict[str, tuple[str, bytes]],
    request_id: str,
    digest: str,
    execute: Callable[[], bytes],
) -> bytes:
    previous = cache.get(request_id)
    if previous is not None:
        if previous[0] != digest:
            raise ValueError("request_id reused with different mutation payload")
        cache.move_to_end(request_id)
        return previous[1]

    result = execute()
    cache[request_id] = (digest, result)
    cache.move_to_end(request_id)
    if len(cache) > _MAX_REPLAY_CACHE:
        cache.popitem(last=False)
    return result
