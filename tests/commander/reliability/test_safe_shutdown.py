"""未决控制不能报告正常退出，归档需要读完最后一个提交。"""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from commander import main
from commander.infrastructure import control_archive

pytestmark = pytest.mark.module


def test_unsettled_stop_exits_nonzero(monkeypatch: pytest.MonkeyPatch) -> None:
    async def serve() -> None:
        service = Mock(stop=AsyncMock(return_value=frozenset({"WTG_SIM01"})))
        await main._shutdown(service, None, asyncio.Event())

    monkeypatch.setattr(main, "serve", serve)
    assert main.main() == 1


async def test_final_archive_reads_after_service_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    finish = asyncio.Event()
    sink = Mock(close=AsyncMock())
    initial = json.dumps(
        {
            "requested_value": "1500",
            "device_id": "d",
            "point_id": "p",
            "config_reference": "v",
            "request_id": "r",
            "command_id": "c",
        }
    )
    event = json.dumps(
        {
            "event_type": "COMPLETED",
            "state": "SUCCEEDED",
            "occurred_at": "2026-12-24T00:00:00.223456+00:00",
            "detail_json": json.dumps({"dispatched_at": "2026-12-24T00:00:00.123456+00:00"}),
        }
    )

    def read(path: Path, cursor: int) -> list[tuple[int, str, str]]:
        assert finish.is_set()
        return [(1, initial, event)]

    monkeypatch.setattr(control_archive, "_read", read)
    service = Mock(stop=AsyncMock(return_value=frozenset()))
    task = asyncio.create_task(control_archive._follow(sink, tmp_path, {}, 0, finish))
    await main._shutdown(service, task, finish)
    sink.timing.assert_called_once()
    assert sink.timing.call_args is not None and sink.offer.call_args is not None
    terminal = sink.timing.call_args.kwargs
    assert terminal["detail"] == {"T24": str(terminal["at"]), "state": "SUCCEEDED"}
    assert terminal["at"] - sink.offer.call_args.kwargs["source_ns"] == 100_000_000
    sink.offer.assert_called_once()
    assert sink.offer.call_args.kwargs["command"] == "c"
    sink.close.assert_awaited_once()


@pytest.mark.parametrize("state", ["SUPERSEDED", "TIMEOUT", "UNAVAILABLE"])
async def test_archive_without_measurement_keeps_decision(tmp_path, monkeypatch, state):
    finish = asyncio.Event()
    finish.set()
    sink = Mock(close=AsyncMock())
    initial = json.dumps(
        {
            "device_id": "d",
            "point_id": "p",
            "config_reference": "v",
            "request_id": "r",
            "command_id": "c",
        }
    )
    event = json.dumps(
        {
            "event_type": "FEEDBACK",
            "feedback_state": state,
            "feedback_reason": "decision",
            "occurred_at": "2026-12-24T00:00:00.123456+00:00",
        }
    )
    monkeypatch.setattr(control_archive, "_read", lambda *_: [(1, initial, event)])
    await control_archive._follow(sink, tmp_path, {}, 0, finish)
    sink.timing.assert_not_called()
    sink.offer.assert_called_once()
    args = sink.offer.call_args.kwargs
    assert (args["quality"], args["value"], args["stage"], args["unit"]) == (
        state,
        "decision",
        "feedback",
        "",
    )
