"""实时出口测试结束时检查本用例启动的调度任务。"""

import asyncio
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta, tzinfo
from time import monotonic

import pytest

from sink_service.application import realtime
from sink_service.application.realtime import RealtimeEngine


@pytest.fixture(autouse=True)
async def check_scheduler_cleanup() -> AsyncIterator[None]:
    existing = asyncio.all_tasks()
    yield
    leaked = [
        task
        for task in asyncio.all_tasks() - existing
        if getattr(task.get_coro(), "cr_code", None) is RealtimeEngine._run.__code__
    ]
    if leaked:
        for task in leaked:
            task.cancel()
        await asyncio.gather(*leaked, return_exceptions=True)
        pytest.fail(f"Realtime scheduler tasks still active after test: {len(leaked)}")


@pytest.fixture(params=["system", "steady"])
def sample_utc(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> Callable[[], datetime]:
    """保留真实 UTC 路径，以连续 UTC 对照组区分时钟变化与重试故障。"""
    if request.param == "system":
        return lambda: datetime.now(UTC)

    base = datetime.now(UTC)
    started = monotonic()

    class Clock:
        @staticmethod
        def now(tz: tzinfo = UTC) -> datetime:
            assert tz is UTC
            return base + timedelta(seconds=monotonic() - started)

    monkeypatch.setattr(realtime, "datetime", Clock)
    return Clock.now
