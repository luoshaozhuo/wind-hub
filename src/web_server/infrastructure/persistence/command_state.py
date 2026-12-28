"""记录人工操作的独立状态证据，只接收在线监控的原始采样。"""

from __future__ import annotations

import json
import math
import sqlite3
from typing import Any


def encode(value: Any) -> bytes:
    return json.dumps(value, allow_nan=False).encode()


def initialize_checks(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS command_check(
        op TEXT PRIMARY KEY, farm TEXT NOT NULL, device TEXT NOT NULL, version TEXT NOT NULL,
        signal TEXT NOT NULL, expected BLOB NOT NULL, tolerance REAL NOT NULL,
        deadline INTEGER NOT NULL, restart INTEGER NOT NULL, stopped INTEGER,
        matched INTEGER, actual BLOB) STRICT""")
    db.execute("CREATE INDEX IF NOT EXISTS check_window ON command_check(farm,version,deadline)")


def reserve_check(
    db: sqlite3.Connection, op: str, body: dict[str, Any], check: dict[str, Any], at: int
) -> None:
    """写前固化已审核的操作条件，错配或重复登记不发送。"""
    with db:
        db.execute(
            "INSERT INTO command_check VALUES(?,?,?,?,?,?,?,?,?,NULL,NULL,NULL)",
            (
                op,
                body["farm_id"],
                body["device_id"],
                check["version"],
                check["state_signal"],
                encode(check["expected_state"]),
                check["tolerance"],
                at + check["timeout_ms"],
                check["restart"],
            ),
        )


def observe_checks(
    db: sqlite3.Connection, farm: str, version: str, observations: dict[str, Any], at: int
) -> None:
    """保留窗口内最新匹配时刻，禁止借同设备其他点的时间戳刷新旧值。"""
    for op, device, signal, raw, tolerance, deadline, restart, stopped in db.execute(
        "SELECT op,device,signal,expected,tolerance,deadline,restart,stopped FROM command_check "
        "WHERE farm=? AND version=? AND deadline>=?",
        (farm, version, at),
    ).fetchall():
        sample = observations.get(device, {}).get(signal)
        if not sample:
            continue
        _, value, stamp = sample
        target = json.loads(raw)
        if not 0 < stamp <= at <= deadline or type(value) not in {float, int, bool}:
            continue
        if restart:
            if value is False:
                db.execute(
                    "UPDATE command_check SET stopped=?,matched=NULL,actual=NULL WHERE op=? "
                    "AND (matched IS NULL OR matched<?) "
                    "AND (stopped IS NULL OR stopped<?)",
                    (stamp, op, stamp, stamp),
                )
            if not stopped or stamp <= stopped or value is not True:
                continue
        if type(target) is bool:
            if value is not target:
                continue
        elif type(value) is bool or not math.isfinite(value) or abs(value - target) > tolerance:
            continue
        db.execute(
            "UPDATE command_check SET matched=?,actual=? WHERE op=? "
            "AND (matched IS NULL OR matched<?)",
            (stamp, encode(value), op, stamp),
        )


def business_state(
    db: sqlite3.Connection, op: str, protocol: str, completed_ns: int, at: int
) -> str:
    """协议结果独立保留，业务成功要求应答后有效状态。"""
    if protocol != "SUCCEEDED":
        return protocol
    row = db.execute(
        "SELECT deadline,matched,restart,stopped FROM command_check WHERE op=?", (op,)
    ).fetchone()
    if not row or completed_ns <= 0:
        return "UNKNOWN"
    deadline, matched, restart, stopped = row
    if restart and (not stopped or completed_ns >= stopped * 1_000_000):
        matched = None
    if matched and completed_ns < matched * 1_000_000 and matched <= deadline:
        return "SUCCEEDED"
    return "TIMEOUT" if at >= deadline else "VERIFYING"
