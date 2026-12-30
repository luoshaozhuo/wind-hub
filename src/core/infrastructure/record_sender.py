"""运行记录发送器。控制调用方不持有网络连接，不等待空位或消息确认。"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import secrets
import tempfile
import threading
import time
from collections import Counter, deque
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from core.configuration.run_records import BATCH, HEADER, SIZE, Layout, frames

_LOG = logging.getLogger(__name__)
Publish = Callable[[bytes], Awaitable[None]]


class Sender:
    """每实例一个后台循环，排队和在途合计受字节及条数双重限制。"""

    def __init__(
        self,
        layout: Layout,
        publish: Publish,
        path: Path,
        *,
        limit: int = 3000,
        capacity: int = 32 * 1024 * 1024,
        ttl: float = 600,
    ) -> None:
        if not 0 < limit <= 1000000 or not 0 < capacity <= 2**30 or not 0 < ttl <= 86400:
            raise ValueError("非法队列配置")
        self.layout = layout
        self.publish = publish
        self.path = path
        self.limit = limit
        self.capacity = capacity
        self.ttl = int(ttl * 1000000)
        self.count: Counter[str] = Counter()
        self.pending: deque[bytes] = deque()
        self.snapshots: deque[tuple[int, int, int, tuple[Any, ...]]] = deque()
        self.reserve = layout.reservation
        self.encode_wake: asyncio.Event | None = None
        self.active: dict[int, list[bytes]] = {}
        self.size = 0
        self.items = 0
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="run-records")
        self.loop: asyncio.AbstractEventLoop | None = None
        self.wake: asyncio.Event | None = None
        self.last_error = ""
        self.shutdown: Callable[[], Awaitable[None]] | None = None

    def offer(
        self, start: int, end: int, values: tuple[Any, ...], rid: int | None = None
    ) -> int | None:
        """只创建紧凑的独立值副本，失败不向主业务传播。"""
        try:
            key = secrets.randbits(63) or 1 if rid is None else rid
            if len(values) != len(self.layout.fields) or min(start, key) <= 0 or start > end:
                raise ValueError("无效记录头或字段数")
            with self.lock:
                if self.stop.is_set() or not self._space(self.reserve):
                    self.count["rejected"] += 1
                    return None
                notify = not self.snapshots
                self.snapshots.append((start, key, end, values))
                self.items += 1
                self.size += self.reserve
                self.count["accepted"] += 1
                if notify and self.loop and self.encode_wake:
                    self.loop.call_soon_threadsafe(self.encode_wake.set)
            return key
        except Exception as exc:
            self._error("encode", exc)
        return None

    def _error(self, reason: str, exc: Exception) -> None:
        self.count[reason] += 1
        self.last_error = type(exc).__name__
        if reason != "encode" and self.count[reason] in (1, 10, 100, 1000):
            _LOG.warning("运行记录异常 %s %s", reason, self.last_error)

    def _space(self, charge: int) -> bool:
        while self.items >= self.limit or self.size + charge > self.capacity:
            if self.pending:
                self._release(self.pending.popleft(), "overflow")
            elif self.snapshots:
                self.snapshots.popleft()
                self.size -= self.reserve
                self.items -= 1
                self.count["overflow"] += 1
            else:
                return False
        return True

    def _put(self, row: bytes) -> bool:
        with self.lock:
            if not self._space(len(row) + 64):
                self.count["rejected"] += 1
                return False
            self.pending.append(row)
            self.items += 1
            self.size += len(row) + 64
            self.count["restored"] += 1
            return True

    def _release(self, row: bytes, reason: str) -> None:
        self.size -= len(row) + 64
        self.items -= 1
        self.count[reason] += 1

    def _encode_one(self) -> bool:
        with self.lock:
            if not self.snapshots:
                return False
            job = self.snapshots.popleft()
        try:
            row = self.layout.encode(*job)
        except Exception as exc:
            with self.lock:
                self.size -= self.reserve
                self.items -= 1
                self._error("encode", exc)
        else:
            with self.lock:
                self.size += len(row) + 64 - self.reserve
                self.pending.append(row)
        return True

    async def _encode(self) -> None:
        assert self.encode_wake and self.wake
        while not self.stop.is_set():
            self.encode_wake.clear()
            for _ in range(32):
                if not self._encode_one():
                    break
            if self.pending:
                self.wake.set()
            if self.snapshots:
                await asyncio.sleep(0)
            else:
                await self.encode_wake.wait()

    def _batch(self, slot: int) -> bytes:
        now = time.time_ns() // 1000
        with self.lock:
            rows = self.active.setdefault(slot, [])
            if rows:
                kept = []
                for row in rows:
                    if now - HEADER.unpack_from(row)[6] > self.ttl:
                        self._release(row, "expired")
                    else:
                        kept.append(row)
                rows[:] = kept
            if not rows:
                size = 0
                for _ in range(min(128, max(1, self.limit // 3), len(self.pending))):
                    row = self.pending[0]
                    if size + 4 + len(row) > BATCH or (
                        rows and size + len(row) + 64 * (len(rows) + 1) > self.capacity // 3
                    ):
                        break
                    self.pending.popleft()
                    if now - HEADER.unpack_from(row)[6] > self.ttl:
                        self._release(row, "expired")
                        continue
                    rows.append(row)
                    size += 4 + len(row)
        return b"".join(SIZE.pack(len(r)) + r for r in rows)

    async def _send(self, slot: int) -> None:
        assert self.wake
        delay = 0.05
        while not self.stop.is_set():
            self.wake.clear()
            data = self._batch(slot)
            if not data:
                if self.pending:
                    continue
                await self.wake.wait()
                continue
            try:
                await asyncio.wait_for(self.publish(data), 1)
            except Exception as exc:
                self._error("retry", exc)
                await asyncio.sleep(delay)
                delay = min(2.0, delay * 2)
            else:
                delay = 0.05
                with self.lock:
                    for row in self.active.pop(slot):
                        self._release(row, "confirmed")
                await asyncio.sleep(0)

    async def _serve(self) -> None:
        self.loop = asyncio.get_running_loop()
        self.wake = asyncio.Event()
        self.encode_wake = asyncio.Event()
        self._restore()
        tasks = [asyncio.create_task(self._send(i)) for i in range(2)]
        tasks.append(asyncio.create_task(self._encode()))
        try:
            while not self.stop.is_set():
                done, _ = await asyncio.wait(
                    tasks, timeout=0.05, return_when=asyncio.FIRST_COMPLETED
                )
                for task in done:
                    if task.cancelled():
                        raise RuntimeError("发送器异常取消")
                    task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if self.shutdown:
                await self.shutdown()

    def _run(self) -> None:
        try:
            asyncio.run(self._serve())
        except Exception as exc:
            self._error("worker", exc)
        finally:
            self.stop.set()
            try:
                while self._encode_one():
                    pass
                self._save()
            except Exception as exc:
                self._error("save", exc)

    def close(self, timeout: float = 2) -> None:
        self.stop.set()
        if self.thread.ident is not None:
            self.thread.join(timeout)
            if self.thread.is_alive():
                self._error("timeout", TimeoutError())

    def _save(self) -> None:
        """停机后仅保存未确认帧，不在持锁期间执行磁盘操作。"""
        with self.lock:
            rows = [r for group in self.active.values() for r in group] + list(self.pending)
        if not rows:
            if not self.count["corrupt"]:
                self.path.unlink(missing_ok=True)
            return
        if self.count["corrupt"]:
            raise ValueError("保留损坏文件")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as f:
                tmp = Path(f.name)
                digest = hashlib.sha256()
                for row in rows:
                    frame = SIZE.pack(len(row)) + row
                    digest.update(frame)
                    f.write(frame)
                f.write(digest.digest())
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)

    def _restore(self) -> None:
        try:
            with self.path.open("rb") as f:
                data = f.read(self.capacity + 4 * self.limit + 33)
            body = data[:-32]
            if (
                len(body) > self.capacity + 4 * self.limit
                or hashlib.sha256(body).digest() != data[-32:]
            ):
                raise ValueError("交接校验失败")
            pos = 0
            while pos < len(body):
                n = SIZE.unpack_from(body, pos)[0]
                row = frames(body[pos : pos + 4 + n])[0]
                if HEADER.unpack_from(row)[2:4] != self.layout.key[:2]:
                    raise ValueError("任务不匹配")
                self._put(row)
                pos += 4 + n
        except FileNotFoundError:
            return
        except Exception as exc:
            self._error("corrupt", exc)
