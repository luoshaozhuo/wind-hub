"""软件对端独立观测后，反馈事件归档前及请求身份冲突后强杀。"""

import asyncio
import signal
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from commander.domain.command import Feedback
from tests.commander.execution import test_protocol_process as p


def child(path, pipe, protocol, port, cut):
    async def main():
        driver, point = await p._native(protocol, port)
        loop = asyncio.get_running_loop()
        with ThreadPoolExecutor(1) as worker:
            journal = await loop.run_in_executor(worker, p.EventRepository, path)
            buffer = p.BufferedJournal(initial_sequence=0)
            persistence = p.PersistenceWorker(buffer, journal, worker)
            persistence.start()
            control = p.CommandControl(journal, worker, buffer)
            executor = p.QueuedExecutor(
                control, lambda _: driver, lambda _: True, p.prepare_write
            )
            spec = replace(
                p.make_spec(point, value=True if protocol == "iec104" else 19.5),
            )
            k = {"caller_id": "gateway", "request_id": "one"}
            (command,) = await executor.accept([spec], **k)
            result = await p.wait_for_result(executor, command, timeout=10)
            assert result.state is p.CommandState.SUCCEEDED
            async with asyncio.timeout(8):
                while not await control.feedback_pending("", 16):
                    await asyncio.sleep(0.01)
            pipe.send(command.command_id)
            observed, at = await asyncio.to_thread(pipe.recv)
            assert observed == spec.value
            if protocol != "iec104":
                assert (await driver.read_one(point)).value == observed
            else:
                async with asyncio.timeout(5):
                    while (1, 1001) in driver._unsettled_controls:
                        await asyncio.sleep(0.01)
            # 对端控制值未构成独立业务测点证据，只记待定。
            await control.append_feedback(
                command.command_id, Feedback("PENDING", at, observed, 0.0)
            )
            if cut != "archive":
                altered = replace(
                    spec,
                    **(
                        {"config_reference": "rev2"}
                        if cut == "config"
                        else {"device_id": "WT02"}
                    ),
                )
                with pytest.raises(FileExistsError):
                    await executor.accept([altered], **k)
                (same,) = await executor.accept([spec], **k)
                assert same.command_id == command.command_id
            pipe.send("ready")
            await asyncio.Event().wait()

    asyncio.run(main())


@pytest.mark.asyncio
@pytest.mark.parametrize("protocol", ["ads", "iec104", "modbus"])
@pytest.mark.parametrize("cut", ["archive", "config", "device"])
async def test_kill_before_publish(tmp_path, protocol, cut):
    path = tmp_path / "commands.sqlite3"
    async with p._peer(protocol) as (port, read, _, _):
        parent, remote = p._CTX.Pipe()
        proc = p._CTX.Process(target=child, args=(path, remote, protocol, port, cut))
        proc.start()
        remote.close()
        try:
            key = await p._receive(parent)
            expected = [("C_SC_NA_1", 1001, True)] if protocol == "iec104" else [19.5]
            history = await read()
            assert history == expected
            parent.send(
                (
                    history[0][-1] if protocol == "iec104" else history[0],
                    datetime.now(UTC),
                )
            )
            assert await p._receive(parent) == "ready"
            proc.kill()
            await asyncio.to_thread(proc.join, 5)
            assert proc.exitcode == -signal.SIGKILL
            with closing(p.EventRepository(path)) as journal:
                assert journal.recover() == ()
                assert journal.get(key).state is p.CommandState.SUCCEEDED
                assert journal.feedback(key).state == "PENDING"
                assert len(journal.get_request("one", "gateway")) == 1
                assert journal.get(key).command.spec.config_reference == "ref-abc"
                assert journal.get(key).command.spec.device_id == "WT01"
                assert [e["event_type"] for e in journal.pending_events()].count(
                    "FEEDBACK"
                ) == 1
                assert journal.latest_receive_seq() == 1
                assert await read() == expected
        finally:
            if proc.is_alive():
                proc.kill()
                await asyncio.to_thread(proc.join, 5)
            parent.close()
