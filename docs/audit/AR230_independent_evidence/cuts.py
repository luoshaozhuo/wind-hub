"""AR230 在原生软件对端检查接纳前强杀与对端观测后强杀。"""

import asyncio
import signal
import sqlite3
from contextlib import closing

import pytest

from tests.commander.execution.test_protocol_process import (
    _CTX,
    CommandState,
    EventRepository,
    _peer,
    _receive,
    _writer_process,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("protocol", ["modbus", "ads", "iec104"])
@pytest.mark.parametrize("cut", ["before_accept", "after_peer_observation"])
async def test_independent_boundary(tmp_path, protocol, cut):
    path = tmp_path / "commands.sqlite3"
    async with _peer(protocol) as (port, read, _, _):
        parent, child = _CTX.Pipe()
        proc = _CTX.Process(
            target=_writer_process,
            args=(path, child, port),
            kwargs={"protocol": protocol},
        )
        proc.start()
        child.close()
        try:
            assert await _receive(parent) == "owner"
            expected = []
            with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
                if cut == "after_peer_observation":
                    parent.send("submit")
                    identity = await _receive(parent)
                    expected = (
                        [("C_SC_NA_1", 1001, True)] if protocol == "iec104" else [19.5]
                    )
                    async with asyncio.timeout(10):
                        while not await read():
                            await asyncio.sleep(0.02)
                        while (
                            db.execute(
                                "SELECT count(*) FROM command_events "
                                "WHERE command_id=? AND event_kind='COMPLETED'",
                                (identity,),
                            ).fetchone()[0]
                            < 1
                        ):
                            await asyncio.sleep(0.02)
                else:
                    assert db.execute(
                        "SELECT count(*) FROM command_events"
                    ).fetchone() == (0,)
                assert await read() == expected
            proc.kill()
            await asyncio.to_thread(proc.join, 5)
            assert proc.exitcode == -signal.SIGKILL
            with closing(EventRepository(path)) as journal:
                assert journal.recover() == ()
                assert journal.recovery_blocked_devices() == frozenset()
                if cut == "before_accept":
                    assert journal.latest_receive_seq() == 0
                else:
                    assert journal.get(identity).state is CommandState.SUCCEEDED
                    assert journal.feedback(identity) is None
                assert await read() == expected
        finally:
            if proc.is_alive():
                proc.kill()
                await asyncio.to_thread(proc.join, 5)
            parent.close()
