"""规模工况只允许同设备、同源微秒、同列有效点计入覆盖。"""

from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import nats
import pytest
from nats.js.errors import NotFoundError

from contracts import acquisition_frame as frame
from tests.e2e import capacity_coverage as capacity
from tests.e2e.capacity_coverage import reconcile

pytestmark = [pytest.mark.functional, pytest.mark.module]
GOOD = bytes([1]) * 500
ROW = ["WTG_CAP001", 123, "55" * 125]


def test_duplicates_and_unrelated_times_do_not_cover_missing_batches() -> None:
    source = {123: GOOD, 124: GOOD}
    result = reconcile("WTG_CAP001", source, [ROW, ROW, [ROW[0], 125, ROW[2]]], 1000, 100, 200)
    assert result == {
        "source_points": 1000,
        "matched_points": 500,
        "credited_points": 500,
        "extra_batches": 1,
    }


def test_quality_requires_same_source_and_terminal_column() -> None:
    source = {123: bytes([0]) + GOOD[1:]}
    result = reconcile("WTG_CAP001", source, [[ROW[0], 123, "51" + "55" * 124]], 500, 100, 200)
    assert result["matched_points"] == 498


@pytest.mark.parametrize(
    "bad",
    [
        ["other", 123, ROW[2]],
        [ROW[0], 200, ROW[2]],
        [ROW[0], 99, ROW[2]],
        [ROW[0], 123, "ff" * 125],
        [ROW[0], 124, "55"],
    ],
)
def test_invalid_evidence_rejected(bad: list[object]) -> None:
    with pytest.raises(AssertionError):
        reconcile("WTG_CAP001", {123: GOOD}, [ROW, bad], 500, 100, 200)


@pytest.mark.parametrize(("count", "seconds"), [(30, 120), (100, 180)])
def test_frozen_drain_deadline(count: int, seconds: int) -> None:
    from tests.support.qualification_vendor import capacity_drain_seconds

    assert capacity_drain_seconds(count) == seconds


@pytest.mark.asyncio
async def test_window_waits_for_all_bound_consumers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """连续确认位置未到水位时，即使下游暂空也不能提前结束。"""
    route = "wh.hist.batch.task.WTG_CAP001"
    layout = frame.Layout(
        "wtg",
        "dev_" + "1" * 64,
        "pt_" + "2" * 64,
        tuple(f"p{i:03d}" for i in range(500)),
        "farm",
        "collector",
    )
    stamp = 1790000000000000
    payload = frame.encode_good_floats(
        route,
        frame.binding("farm", "collector", layout.device_config_id),
        stamp,
        stamp,
        500,
        [1.0] * 500,
        16777216,
    )
    js = Mock()
    js.get_last_msg = AsyncMock(
        return_value=SimpleNamespace(
            subject=route, seq=42, data=payload, headers={"Nats-Msg-Id": frame.origin(route, stamp)}
        )
    )

    def info(floor: int) -> SimpleNamespace:
        return SimpleNamespace(
            config=SimpleNamespace(filter_subject="wh.hist.batch.task.*"),
            ack_floor=SimpleNamespace(stream_seq=floor),
            num_pending=1,
            num_ack_pending=0,
        )

    js.consumer_info = AsyncMock(side_effect=[info(42), info(41), info(52), info(42)])
    client = SimpleNamespace(jetstream=lambda: js, close=AsyncMock())
    monkeypatch.setenv("TEST_BROKER", "nats://127.0.0.1")
    monkeypatch.setattr(nats, "connect", AsyncMock(return_value=client))
    monkeypatch.setattr(capacity, "asyncio", SimpleNamespace(sleep=AsyncMock()))
    output = tmp_path / "source.jsonl"
    result = await capacity.wait_source_window(
        {"url_env": "TEST_BROKER", "stream": "TEST"},
        {route: layout},
        {"a": "wh.hist.batch.task", "b": "wh.hist.batch.task"},
        stamp,
        time.monotonic() + 5,
        output,
    )
    assert result
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert [r["consumers"]["b"]["ack_floor"] for r in rows] == [41, 42]
    assert js.get_last_msg.await_count == 1
    client.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_missing_source_route_runs_out_of_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """缺源不允许按无积压签发。"""
    js = Mock()
    js.get_last_msg = AsyncMock(side_effect=NotFoundError())
    js.consumer_info = AsyncMock(
        return_value=SimpleNamespace(
            config=SimpleNamespace(filter_subject="wh.hist.batch.task.*"),
            ack_floor=SimpleNamespace(stream_seq=12),
            num_pending=0,
            num_ack_pending=0,
        )
    )
    client = SimpleNamespace(jetstream=lambda: js, close=AsyncMock())
    monkeypatch.setenv("TEST_BROKER", "nats://127.0.0.1")
    monkeypatch.setattr(nats, "connect", AsyncMock(return_value=client))
    monkeypatch.setattr(capacity, "time", SimpleNamespace(monotonic=Mock(side_effect=[0, 1, 1])))
    result = await capacity.wait_source_window(
        {"url_env": "TEST_BROKER", "stream": "TEST"},
        {"wh.hist.batch.task.x": Mock()},
        {"a": "wh.hist.batch.task"},
        10,
        1,
        tmp_path / "source.jsonl",
    )
    assert not result
    client.close.assert_awaited_once()
