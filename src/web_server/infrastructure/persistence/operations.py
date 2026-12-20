"""操作意图、授权快照和不可替换的回执绑定。"""

import sqlite3
from typing import Any

from web_server.application.use_cases.access import check_replay
from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.persistence.store import encode, now


def record_items(
    db: sqlite3.Connection,
    op: str,
    host: str,
    names: list[str],
    state: str,
    actual: dict[str, dict[str, Any]] | None = None,
) -> None:
    """在外部动作前后分开提交，异常或进程退出时仍能逐项回读。"""
    with db:
        for name in names:
            item = {"hostId": host, "id": name, "state": state}
            if actual is not None:
                item["actual"] = actual[name]["state"]
            db.execute(
                """INSERT INTO operation_item VALUES('web',?,'deployment',?,?,?,?,?)
            ON CONFLICT(domain,op_id,action,target) DO UPDATE SET state=excluded.state,
            receipt=excluded.receipt""",
                (op, name, op, host, state, encode(item)),
            )


def bind_receipt(db: sqlite3.Connection, op: str, service: str, device: str, command: str) -> None:
    require(command, Reason.INVALID_RECEIPT)
    with db:
        updated = db.execute(
            "UPDATE operation_item SET state='accepted',receipt=? WHERE domain='web' AND op_id=? "
            "AND action='command' AND instance=? AND target=? AND (receipt IS NULL OR receipt=?)",
            (command.encode(), op, service, device, command.encode()),
        )
        require(updated.rowcount == 1, Reason.INVALID_RECEIPT, "指令回执与下发记录不符")


def reserve_command(db: sqlite3.Connection, op: str, device: str, instance: str) -> None:
    with db:
        db.execute(
            "INSERT INTO operation_item VALUES('web',?,'command',?,?,?,'pending',NULL)",
            (op, device, op, instance),
        )


def replay(
    db: sqlite3.Connection, op: str, actor: str, fingerprint: str, access: bytes
) -> bytes | None:
    old = db.execute("SELECT * FROM operation WHERE domain='web' AND id=?", (op,)).fetchone()
    if old:
        require(old["fingerprint"] == fingerprint, Reason.CONFLICT, "操作编号冲突")
        binding = db.execute(
            "SELECT receipt FROM operation_item WHERE domain='web' AND op_id=? "
            "AND action='access' AND target=?",
            (op, actor),
        ).fetchone()
        check_replay(
            binding[0] if binding else None,
            access,
        )
        require(old["reply"], Reason.CONFLICT, "需核查原操作结果，请勿重复提交")
        return bytes(old["reply"])
    return None


def reserve(
    db: sqlite3.Connection,
    op: str,
    actor: str,
    action: str,
    scope: str,
    fingerprint: str,
    access: bytes,
) -> None:
    db.execute(
        "INSERT INTO operation VALUES('web',?,?,?,?,?,'pending',?,NULL)",
        (op, actor, action, scope, fingerprint, now()),
    )
    db.execute(
        "INSERT INTO operation_item VALUES('web',?,'access',?,?,NULL,'bound',?)",
        (op, actor, op, access),
    )
    db.commit()
