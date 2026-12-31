"""独立运行记录的精度、历史、并发、退避和交接。"""

from __future__ import annotations

import asyncio
import struct
import time
from pathlib import Path

import pytest

from core.configuration.record_catalog import Catalog, Task, history, publish
from core.configuration.run_records import HEADER, Field, Layout, frames
from core.infrastructure.record_sender import Sender

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


def layout(n: int = 2) -> Layout:
    return Layout(
        1,
        1,
        (Field("p", "d", (n,)), Field("sample", "i", (n, 3))),
        tuple(map(str, range(n))),
        "one",
    )


def wait_for_count(sender: Sender, name: str, count: int) -> None:
    until = time.monotonic() + 4
    while sender.count[name] < count and time.monotonic() < until:
        time.sleep(0.005)
    assert sender.count[name] >= count


@pytest.mark.parametrize("n", [100, 200])
def test_precision(n: int) -> None:
    item = layout(n)
    p = tuple(None if i % 5 == 0 else 0.13456789012345 * i for i in range(n))
    samples = tuple((i, -i, None) for i in range(n))
    row = item.encode(10, 2, 11, (p, samples))
    assert item.decode(row) == {"p": p, "sample": samples}
    for bad in (row[:-1], row + b"0", row[:12]):
        with pytest.raises((ValueError, struct.error)):
            item.decode(bad)
    with pytest.raises(ValueError):
        layout(60000)
    with pytest.raises(ValueError):
        item.encode(10, 2, 11, ((2**55 + 1,), ()))
    with pytest.raises(ValueError):
        item.encode(10, 2, 11, ((float("nan"),), ()))


def test_mapping(tmp_path: Path) -> None:
    task = Task(role="commander", task=2, devices=("a", "b"), revision="r")
    newer = task.model_copy(update={"devices": ("b", "a", "c")})
    for t in (task, newer):
        publish(tmp_path, Catalog(farm="a", tasks=(t,)))
        assert Catalog.load(tmp_path).tasks == (t,)
    old = history(tmp_path, task.layout().key)
    assert old.devices == ("a", "b") and old.key[2] == newer.layout().key[2]
    assert old.key[3] != newer.layout().key[3]
    row = old.encode(
        100,
        2,
        101,
        (
            None,
            7,
            100,
            1,
            0,
            0,
            1,
            0,
            None,
            None,
            None,
            None,
            (8,),
            (1,),
            (2,),
            (0.0,),
            (None,),
            (None,),
            (None,),
            (1,),
            (0,),
        ),
    )
    with pytest.raises(ValueError):
        newer.layout().decode(row)
    assert old.decode(row)["device_index"] == (1,)
    with pytest.raises(ValueError):
        publish(tmp_path, Catalog(farm="b", tasks=(task,)))


async def offline(data: bytes) -> None:
    raise TimeoutError


def offer(s: Sender, i: int) -> None:
    now = time.time_ns() // 1000
    assert s.offer(now, now, ((0.0, None), ((i,),)), i) == i


def test_handoff(tmp_path: Path) -> None:
    path = tmp_path / "pending"
    s = Sender(layout(), offline, path, limit=3)
    for i in range(1, 6):
        offer(s, i)
    assert s.count["overflow"] == 2 and s.items == 3
    assert s.offer(1, 2, ()) is None and s.count["encode"] == 1
    s.thread.start()
    wait_for_count(s, "retry", 1)
    s.close()
    assert path.exists() and not s.thread.is_alive()
    ids: list[int] = []

    async def ack(data: bytes) -> None:
        ids.extend(HEADER.unpack_from(row)[1] for row in frames(data))
        if len(ids) == 3:
            raise TimeoutError

    restored = Sender(layout(), ack, path)
    restored.thread.start()
    wait_for_count(restored, "confirmed", 3)
    restored.close()
    assert ids == [3, 4, 5, 3, 4, 5] and not path.exists()
    assert restored.size == restored.items == 0


def test_expiry_damage_and_failed_save(tmp_path: Path) -> None:
    path = tmp_path / "bad"
    path.write_bytes(b"corrupt")
    s = Sender(layout(), offline, path)
    assert s.offer(1, 2, ((0.0,), ())) is not None
    s.thread.start()
    wait_for_count(s, "expired", 1)
    s.close()
    assert path.read_bytes() == b"corrupt" and s.count["corrupt"] == 1
    bad = Sender(layout(), offline, path / "file")
    offer(bad, 7)
    bad.thread.start()
    wait_for_count(bad, "retry", 1)
    bad.close()
    assert bad.count["save"] == 1


def test_two_inflight_and_shutdown(tmp_path: Path) -> None:
    async def blocked(data: bytes) -> None:
        await asyncio.Event().wait()

    s = Sender(layout(), blocked, tmp_path / "pending", limit=300)
    for i in range(1, 301):
        offer(s, i)
    s.thread.start()
    deadline = time.monotonic() + 2
    while len(s.active) < 2 and time.monotonic() < deadline:
        time.sleep(0.005)
    assert len(s.active) == 2
    for i in range(301, 401):
        offer(s, i)
    assert s.items == 300 and s.size <= s.capacity
    s.close()
    assert s.path.stat().st_size == s.size - 60 * s.items + 32
    assert not s.thread.is_alive()


def test_abnormal_worker(tmp_path: Path) -> None:
    async def cancelled(data: bytes) -> None:
        raise asyncio.CancelledError

    s = Sender(layout(), cancelled, tmp_path / "pending")
    offer(s, 7)
    s.thread.start()
    s.thread.join(3)
    assert s.count["worker"] == 1 and s.path.is_file()


def test_keep_newest_when_both_slots_stall(tmp_path: Path) -> None:
    s = Sender(layout(), offline, tmp_path / "pending", limit=32)
    for i in range(1, 33):
        offer(s, i)
    while s._encode_one():
        pass
    assert s._batch(0) and s._batch(1)
    for i in range(33, 301):
        offer(s, i)
    assert s.count["rejected"] == 0 and s.count["overflow"] == 268
    assert s.snapshots[-1][1] == 300


def test_web_audit_digest_bytes() -> None:
    item = Task(role="web-server", task=6, revision="x").layout()
    digest = bytes(range(32))
    row = item.encode(1, 2, 3, (1, 2, 3, digest, 1, 10))
    assert bytes(item.decode(row)["request_digest"]) == digest


def test_encode_fault_isolated_in_worker(tmp_path: Path) -> None:
    s = Sender(layout(), offline, tmp_path / "async")
    assert s.offer(1, 2, ((float("nan"),), ())) is not None
    assert not s.count["encode"]
    s.thread.start()
    wait_for_count(s, "encode", 1)
    s.close()
    assert s.items == s.size == 0


def test_background_releases_retry_tasks_before_reload(tmp_path: Path, monkeypatch) -> None:
    """重载时旧驱动的重试协程须在新订阅启动之前退出。"""
    import threading

    from core.infrastructure.record_runtime import background

    started = threading.Event()
    released = threading.Event()
    restarted = threading.Event()
    results = []

    async def retry() -> None:
        try:
            started.set()
            await asyncio.Event().wait()
        finally:
            released.set()

    async def run(path: Path, catalog: Catalog) -> None:
        if not catalog.tasks:
            pending = asyncio.create_task(retry())
            await asyncio.wait([pending])
        else:
            results.append(released.is_set())
            restarted.set()
            await asyncio.Event().wait()

    monkeypatch.setenv("WIND_HUB_RECORD_CATALOG", str(tmp_path))
    publish(tmp_path, Catalog(farm="before", tasks=()))
    with background(run):
        assert started.wait(3)
        time.sleep(0.02)
        publish(
            tmp_path,
            Catalog(
                farm="before", tasks=(Task(role="commander", task=2, devices=("a",), revision="r"),)
            ),
        )
        assert restarted.wait(3)
    assert results == [True]
