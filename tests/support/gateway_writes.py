"""读取 Gateway 已有诊断消息中的协议写入标识。"""

from typing import Any
from unittest.mock import Mock


def write_ids(runtime: Any) -> tuple[str, ...]:
    sink = runtime.observability
    messages = (
        [c.args[1] for c in sink.event.call_args_list if len(c.args) > 1]
        if isinstance(sink, Mock)
        else [item.message for item in sink.events]
    )
    return tuple(m.rsplit(" ", 1)[1] for m in messages if " protocol write event " in m)
