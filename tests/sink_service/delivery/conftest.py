"""实时出口测试结束时检查本用例启动的调度任务。"""

import asyncio
from collections.abc import AsyncIterator

import pytest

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
