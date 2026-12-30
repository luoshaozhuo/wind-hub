"""验证任务取消和重复停机，不依赖实际设备。"""

import asyncio
import threading
from pathlib import Path
from typing import Any

import pytest

from commander.application.service_lifecycle import ServiceState
from commander.infrastructure.persistence.safety_store import SafetyStore
from tests.commander.safety.test_persistence_service_health import (
    _service,
    _shutdown_leaked_resources,
)

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.mock_service]


async def test_stop_after_completed_persistence_is_idempotent(tmp_path: Path) -> None:
    service = _service(tmp_path)
    await service.start()
    try:
        worker = service._persistence
        assert worker is not None
        assert await worker.stop(timeout=2)
        assert await service.stop() == frozenset()
        assert service.health().state is ServiceState.STOPPED
    finally:
        await _shutdown_leaked_resources(service)


@pytest.mark.parametrize("cancel_count", [1, 2])
async def test_cancelled_stop_intent_still_retires_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cancel_count: int
) -> None:
    """取消请求不能让已提交的停机意图与运行态分离，重放旧请求不得重新打开入口。"""
    entered = threading.Event()
    release = threading.Event()

    class HeldIntent(SafetyStore):
        def set_task_intent(self, *args: Any, **kwargs: Any) -> bool:
            if not release.is_set():
                entered.set()
                assert release.wait(5)
            return super().set_task_intent(*args, **kwargs)

    service = _service(tmp_path, journal_cls=HeldIntent)
    await service.start()
    drained: list[str] = []
    original = service.executor.drain_task

    async def drain(device: str) -> None:
        await original(device)
        drained.append(device)

    monkeypatch.setattr(service.executor, "drain_task", drain)
    revision = "persistence-fixture"
    release.set()
    await service.set_task_state("task", True, "initial", revision, "op")
    release.clear()
    try:
        assert service.task_state("task")[2] == "RUNNING"
        task = asyncio.create_task(service.set_task_state("task", False, "s", revision, "op"))
        assert await asyncio.to_thread(entered.wait, 2)
        for _ in range(cancel_count):
            task.cancel()
            await asyncio.sleep(0)
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert service.task_state("task")[2] == "STOPPED"
        assert drained == ["WT01"]
        await service.set_task_state("task", True, "resume", revision, "op")
        await service.set_task_state("task", False, "s", revision, "op")
        assert service.task_state("task")[2] == "RUNNING"
    finally:
        release.set()
        await service.stop()
