"""未决控制不能报告正常退出。"""

from unittest.mock import AsyncMock, Mock

import pytest

from commander import main

pytestmark = pytest.mark.module


def test_unsettled_stop_exits_nonzero(monkeypatch: pytest.MonkeyPatch) -> None:
    async def serve() -> None:
        service = Mock(stop=AsyncMock(return_value=frozenset({"WTG_SIM01"})))
        await main._shutdown(service)

    monkeypatch.setattr(main, "freeze_startup_objects", Mock())
    monkeypatch.setattr(main, "serve", serve)
    assert main.main() == 1
