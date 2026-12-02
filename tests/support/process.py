"""共享测试工具：为真实 TCP 协议测试选择临时空闲端口。"""

from __future__ import annotations

import socket


def free_port() -> int:
    """取一个当前空闲的本地 TCP 端口（随后释放，调用方立即使用）。

    存在理论上的竞态（释放后被其他进程抢占）；测试全部绑定 127.0.0.1
    且立即使用，冲突概率可忽略，冲突时表现为明确的 bind 失败而非挂起。
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])
