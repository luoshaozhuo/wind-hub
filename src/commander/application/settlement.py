"""按物理写入进度推导逐条终态，不触碰队列与设备会话。"""

import re

from commander.domain.command import CommandOutcome, CommandState
from core.application.protocol_contract import ProtocolWriteResult, WriteOutcome


def failure_code(result: ProtocolWriteResult) -> str:
    """保留设备返回的结构化拒绝代码，避免全部压成 DEVICE_REJECTED。"""
    message = result.message or ""
    if len(message) <= 64 and re.fullmatch(r"[A-Z][A-Z0-9_]*", message):
        return message
    return "DEVICE_REJECTED"


def serial_terminal_changes(
    group: tuple[str, ...],
    confirmed: tuple[ProtocolWriteResult, ...],
    error_code: str,
    *,
    unsettled: bool,
    current_unconfirmed: bool = True,
    started_count: int | None = None,
) -> tuple[tuple[str, CommandState, CommandOutcome, str | None], ...]:
    changes: list[tuple[str, CommandState, CommandOutcome, str | None]] = []
    for index, member in enumerate(group):
        if index < len(confirmed):
            actual = confirmed[index]
            if actual.outcome is WriteOutcome.CONFIRMED_SUCCESS:
                state, outcome, code = (
                    CommandState.SUCCEEDED,
                    CommandOutcome.CONFIRMED_SUCCESS,
                    None,
                )
            elif actual.outcome is WriteOutcome.CONFIRMED_FAILURE:
                state, outcome, code = (
                    CommandState.FAILED,
                    CommandOutcome.CONFIRMED_FAILURE,
                    failure_code(actual),
                )
            else:
                state, outcome, code = (
                    CommandState.UNKNOWN,
                    CommandOutcome.UNKNOWN,
                    "WRITE_UNKNOWN",
                )
        elif started_count is not None and index >= started_count:
            state, outcome, code = (
                CommandState.INTERRUPTED,
                CommandOutcome.NOT_SENT,
                "BATCH_ABORTED_NOT_SENT",
            )
        elif unsettled or (current_unconfirmed and index == len(confirmed)):
            state, outcome, code = (
                CommandState.UNKNOWN,
                CommandOutcome.UNKNOWN,
                error_code,
            )
        else:
            state, outcome, code = (
                CommandState.INTERRUPTED,
                CommandOutcome.NOT_SENT,
                "BATCH_ABORTED_NOT_SENT",
            )
        changes.append((member, state, outcome, code))
    return tuple(changes)
