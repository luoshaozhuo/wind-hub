"""仿真写入的预留执行身份。授权仍由独立的服务凭据和原请求卷决定。"""

import hashlib
import re
import secrets


def new_command_id() -> str:
    """同一持久化键保存独立命令随机数和执行随机数，避免第二次提交。"""
    return f"wh2-{secrets.token_hex(12)}-{secrets.token_hex(16)}"


def expected_execution(command_id: str, gateway_id: str) -> str | None:
    """固定绑定原目标网关，旧记录不推断执行身份。"""
    if not re.fullmatch(r"wh2-[0-9a-f]{24}-[0-9a-f]{32}", command_id):
        return None
    return hashlib.sha256(f"{gateway_id}/{command_id}".encode()).hexdigest()[:32]
