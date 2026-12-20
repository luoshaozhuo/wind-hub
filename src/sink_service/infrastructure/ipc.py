"""有界接收子进程回执。超时后禁止推断远端执行结果。"""

import asyncio
import json
from multiprocessing.connection import Connection
from typing import Any

from sink_service.infrastructure.worker_process import MAX_IPC_FRAME_BYTES


def read_response(connection: Connection) -> dict[str, Any]:
    data = json.loads(connection.recv_bytes(MAX_IPC_FRAME_BYTES))
    if not isinstance(data, dict):
        raise ValueError("invalid Sink worker IPC response")
    return data


async def wait_response(connection: Connection, timeout: float) -> dict[str, Any]:
    # Poll times out without leaving an untracked blocked recv thread.
    available = await asyncio.to_thread(connection.poll, timeout)
    if not available:
        raise TimeoutError("Sink worker IPC timed out; operation result UNKNOWN")
    return await asyncio.to_thread(read_response, connection)
