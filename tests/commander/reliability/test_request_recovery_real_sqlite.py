"""重启后只恢复未决设备联锁和防重令牌，不恢复历史指令。"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest

from commander.domain.command import (
    CommandOutcome,
    CommandSpec,
    CommandState,
)
from commander.infrastructure.persistence.safety_store import SafetyStore
from tests.commander.seed_safety import seed_accept, seed_transition

pytestmark = [pytest.mark.reliability, pytest.mark.module]


def _open_repo(writer: ThreadPoolExecutor, path: Path) -> SafetyStore:
    return writer.submit(lambda: SafetyStore(path)).result()


def test_unfinished_commands_recover_conservatively_after_reopen(tmp_path: Path) -> None:
    """⑨：仅 ACCEPTED 与 EXECUTING 无 T3 两种形态，重开后均 UNKNOWN/UNKNOWN。"""
    db_path = tmp_path / "recovery.db"
    writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="src-recover")
    try:
        repo = _open_repo(writer, db_path)
        spec = CommandSpec("WT01", "setpoint_power", 12.5, "ref-v1")
        # 形态一：仅 T1 ACCEPTED，无任何 T2/T3 证据（崩溃于落盘后、调度前）。
        accepted_only = writer.submit(
            lambda: seed_accept(
                repo,
                [spec],
                caller_id="ops-console",
                request_id=f"req-rec-accept-{uuid4().hex}",
            )
        ).result()
        # 形态二：有 T2 EXECUTING 但无 COMPLETED（崩溃于现场交互中途）。
        executing = writer.submit(
            lambda: seed_accept(
                repo,
                [CommandSpec("WT01", "setpoint_power", 7.5, "ref-v1")],
                caller_id="ops-console",
                request_id=f"req-rec-exec-{uuid4().hex}",
            )
        ).result()
        writer.submit(
            lambda: seed_transition(repo, executing[0].command_id, CommandState.EXECUTING)
        ).result()
        # 对照组：已完成指令仅保留防重令牌。
        finished = writer.submit(
            lambda: seed_accept(
                repo,
                [CommandSpec("WT01", "setpoint_power", 3.0, "ref-v1")],
                caller_id="ops-console",
                request_id=f"req-rec-done-{uuid4().hex}",
            )
        ).result()
        writer.submit(
            lambda: seed_transition(repo, finished[0].command_id, CommandState.EXECUTING)
        ).result()
        writer.submit(
            lambda: seed_transition(
                repo,
                finished[0].command_id,
                CommandState.SUCCEEDED,
                outcome=CommandOutcome.CONFIRMED_SUCCESS,
            )
        ).result()
        writer.submit(repo.close).result()

        # “进程重启”：全新仓储对象重开同一数据库，全部内存态已丢失。
        reopened = _open_repo(writer, db_path)
        try:
            recovered = set(writer.submit(reopened.recover).result())
            assert recovered == {
                accepted_only[0].command_id,
                executing[0].command_id,
            }
            assert (
                set(writer.submit(reopened.unknown_commands_for_device, "WT01").result())
                == recovered
            )
            assert not writer.submit(reopened.recover).result()
            for batch in (accepted_only, executing, finished):
                assert writer.submit(reopened.reserved, batch[0].request_id, "ops-console").result()
        finally:
            writer.submit(reopened.close).result()
    finally:
        writer.shutdown(wait=True)
