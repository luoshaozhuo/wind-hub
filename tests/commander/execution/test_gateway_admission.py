"""网关独立请求共享落盘，仍按身份、设备和容量隔离。"""

import asyncio
from typing import Any

import pytest

from commander.application.admission import AdmissionFullError
from commander.application.control import CommandControl
from commander.domain.command import AcceptedCommand
from tests.commander.component_helpers import FakeSession, build_executor, make_spec

pytestmark = pytest.mark.module


async def test_durable_admission_isolated_by_device_and_request(
    control: CommandControl, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered = asyncio.Event()
    release = asyncio.Event()
    original = control.accept
    sessions = {d: FakeSession() for d in ("A", "B")}
    executor = build_executor(control, sessions)

    async def hold(*args: Any, **kwargs: Any) -> tuple[AcceptedCommand, ...]:
        if kwargs["request_id"] == "first":
            entered.set()
            await release.wait()
        return await original(*args, **kwargs)

    monkeypatch.setattr(control, "accept", hold)

    async def send(device: str, key: str) -> tuple[AcceptedCommand, ...]:
        return await executor.accept(
            [make_spec(device=device)], caller_id="gateway", request_id=key
        )

    first = asyncio.create_task(send("A", "first"))
    try:
        await asyncio.wait_for(entered.wait(), 2)
        second = await asyncio.wait_for(send("B", "second"), 2)
        assert second[0].spec.device_id == "B"
        duplicate = asyncio.create_task(send("A", "first"))
        following = asyncio.create_task(send("A", "following"))
        await asyncio.sleep(0)
        assert not duplicate.done() and not following.done() and not sessions["A"].is_open()
        release.set()
        a, b, c = await asyncio.gather(first, duplicate, following)
        assert a == b and a != c
        for item in (a, c, second):
            assert await executor.wait(item[0].command_id)
    finally:
        release.set()
        await first
        await executor.close()


async def test_durable_admission_reserves_global_capacity(
    control: CommandControl, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered = asyncio.Event()
    release = asyncio.Event()
    original = control.accept

    async def hold(*args: Any, **kwargs: Any) -> tuple[AcceptedCommand, ...]:
        if kwargs["request_id"] == "B":
            entered.set()
        await release.wait()
        return await original(*args, **kwargs)

    monkeypatch.setattr(control, "accept", hold)
    executor = build_executor(
        control, {d: FakeSession() for d in "ABC"}, max_queued_batches_global=2
    )

    def start(d: str) -> asyncio.Task[tuple[AcceptedCommand, ...]]:
        return asyncio.create_task(
            executor.accept([make_spec(device=d)], caller_id="gateway", request_id=d)
        )

    first = start("A")
    try:
        second = start("B")
        await asyncio.wait_for(entered.wait(), 2)
        with pytest.raises(AdmissionFullError):
            await asyncio.wait_for(start("C"), 2)
        release.set()
        await asyncio.gather(first, second)
    finally:
        release.set()
        await executor.close()
