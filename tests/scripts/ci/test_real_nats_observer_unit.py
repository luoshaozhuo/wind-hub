"""Strict, read-only JetStream fault-window observer contract tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from tests.cross_module import real_nats_observer as observer

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.mock_service]


class _JetStream:
    def __init__(self, messages: dict[int, Any], *, first: int = 1, last: int = 3):
        self.messages = messages
        self.first = first
        self.last = last
        self.requested: list[int] = []

    async def stream_info(self, stream: str) -> Any:
        assert stream == "WH_HISTORY"
        return SimpleNamespace(state=SimpleNamespace(first_seq=self.first, last_seq=self.last))

    async def get_msg(self, stream: str, *, seq: int) -> Any:
        assert stream == "WH_HISTORY"
        self.requested.append(seq)
        return self.messages[seq]


class _Connection:
    def __init__(self, js: _JetStream) -> None:
        self.js = js
        self.drained = False

    def jetstream(self) -> _JetStream:
        return self.js

    async def drain(self) -> None:
        self.drained = True


@pytest.mark.asyncio
async def test_fault_window_scans_every_sequence_and_retains_sample_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime.now(UTC)
    subject = "wh.hist.batch.farm.collector.task.device"
    messages = {
        2: SimpleNamespace(subject="another.subject", data=b"2"),
        3: SimpleNamespace(subject=subject, data=b"3"),
    }
    js = _JetStream(messages)
    conn = _Connection(js)

    async def connect(**kwargs: Any) -> _Connection:
        assert kwargs["servers"] == ["nats://127.0.0.1:4222"]
        return conn

    def decode(route: str, data: bytes, layout: object, **opts: Any) -> Any:
        assert data == b"3" and route == subject and layout == "test" and opts["mode"] == "reliable"
        return SimpleNamespace(
            device_id="device",
            batch_id="batch-3",
            samples=(
                SimpleNamespace(
                    point_id="p1",
                    sample_id="sample-3",
                    value=12.5,
                    quality="good",
                    sample_time=now,
                ),
            ),
        )

    monkeypatch.setenv("TEST_NATS_URL", "nats://127.0.0.1:4222")
    monkeypatch.setattr(observer.nats, "connect", connect)
    monkeypatch.setattr(observer.frame, "decode", decode)
    ids, rows = await observer._read_window(
        {"url_env": "TEST_NATS_URL", "stream": "WH_HISTORY", "subject": subject, "layout": "test"},
        after_sequence=1,
        since=now - timedelta(seconds=1),
        until=now + timedelta(seconds=1),
    )
    assert js.requested == [2, 3]
    assert ids == ["batch-3"]
    assert [(r["sample_id"], r["quality"], r["time"]) for r in rows] == [("sample-3", "GOOD", now)]
    assert conn.drained


@pytest.mark.asyncio
async def test_pruned_fault_window_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    js = _JetStream({}, first=6, last=9)
    conn = _Connection(js)

    async def connect(**kwargs: Any) -> _Connection:
        return conn

    monkeypatch.setenv("TEST_NATS_URL", "nats://127.0.0.1:4222")
    monkeypatch.setattr(observer.nats, "connect", connect)
    now = datetime.now(UTC)
    with pytest.raises(AssertionError, match="retention pruned"):
        await observer._read_window(
            {
                "url_env": "TEST_NATS_URL",
                "stream": "WH_HISTORY",
                "subject": "wh.hist.batch.farm.collector.task.device",
            },
            after_sequence=1,
            since=now,
            until=now,
        )
    assert conn.drained
