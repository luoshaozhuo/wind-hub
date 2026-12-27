"""十机接纳边界组件试验，使用真实 SQLite 与受控会话，不代替现场闭环。"""

import pytest
from tests.commander.component_helpers import (
    FakeSession,
    build_executor,
    make_spec,
    wait_for_result,
)


@pytest.mark.parametrize(
    "points,total,per", [(19, 20, 2), (20, 19, 2), (20, 20, 1), (20, 20, 2)]
)
async def test_atomic(control, repository, sqlite_writer, points, total, per):
    sessions = {f"WT{i:02}": FakeSession() for i in range(1, 11)}
    executor = build_executor(
        control,
        sessions,
        max_batch_points=points,
        max_queued_batches_global=total,
        max_queued_batches_per_device=per,
    )
    items = [make_spec(p, device=d) for d in sessions for p in ("p1", "p2")]
    try:
        if points == 20:
            accepted = await executor.accept(
                items, request_id="batch20", caller_id="op"
            )
            assert len(accepted) == 20
            for cmd in accepted:
                assert (
                    await wait_for_result(executor, cmd, timeout=3)
                ).state.value == "SUCCEEDED"
        else:
            with pytest.raises(OverflowError):
                await executor.accept(items, request_id="batch20", caller_id="op")
            assert not any(s.one_calls or s.many_calls for s in sessions.values())
            assert sqlite_writer.submit(repository.metrics).result().accepted_total == 0
    finally:
        await executor.close()


@pytest.mark.parametrize("total,per,second", [(1, 1, "WT02"), (2, 1, "WT01")])
async def test_pending(control, total, per, second):
    sessions = {name: FakeSession(write_delay=0.5) for name in ("WT01", "WT02")}
    executor = build_executor(
        control,
        sessions,
        max_queued_batches_global=total,
        max_queued_batches_per_device=per,
    )
    try:
        await executor.accept(
            [make_spec("p1", device="WT01")], request_id="first", caller_id="op"
        )
        with pytest.raises(OverflowError, match="pending batch capacity"):
            await executor.accept(
                [make_spec("p2", device=second)], request_id="second", caller_id="op"
            )
        assert not await control.get_request("second", "op")
    finally:
        await executor.close()
