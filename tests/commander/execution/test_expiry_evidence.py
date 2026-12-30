"""已响应、结果未知及明确未交付的尾项必须分开结算。"""

import pytest

from commander.application.settlement import serial_terminal_changes
from commander.domain.command import CommandOutcome, CommandState
from core.application.protocol_contract import ProtocolWriteResult, WriteOutcome

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


def test_only_unsent_suffix_expires() -> None:
    result = serial_terminal_changes(
        ("p", "q", "r"),
        (ProtocolWriteResult("p", WriteOutcome.CONFIRMED_SUCCESS),),
        "TIMEOUT",
        unsettled=True,
        started_count=2,
        expired_unsent=True,
    )
    assert result[0][1] is CommandState.SUCCEEDED
    assert result[1][1] is CommandState.UNKNOWN
    assert result[2][1:] == (CommandState.EXPIRED, CommandOutcome.NOT_SENT, "EXPIRED_BEFORE_WRITE")
