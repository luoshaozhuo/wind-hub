"""未决控制不能报告正常退出，归档需要读完最后一个提交。"""

import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest

from commander import main
from commander.infrastructure import control_archive

pytestmark = pytest.mark.module


def test_unsettled_stop_exits_nonzero(monkeypatch):
    async def serve():
        service = Mock(stop=AsyncMock(return_value=frozenset({"WTG_SIM01"})))
        await main._shutdown(service, None, asyncio.Event())

    monkeypatch.setattr(main, "serve", serve)
    assert main.main() == 1


async def test_final_archive_reads_after_service_stops(tmp_path, monkeypatch):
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
            "detail_json": json.dumps({"dispatched_at": "2026-12-24T00:00:00.123456+00:00"}),
        }
    )

    def read(path, cursor):
        assert finish.is_set()
        return [(1, initial, event)]

    monkeypatch.setattr(control_archive, "_read", read)
    service = Mock(stop=AsyncMock(return_value=frozenset()))
    task = asyncio.create_task(control_archive._follow(sink, tmp_path, {}, 0, finish))
    await main._shutdown(service, task, finish)
    sink.offer.assert_called_once()
    assert sink.offer.call_args.kwargs["command"] == "c"
    sink.close.assert_awaited_once()
