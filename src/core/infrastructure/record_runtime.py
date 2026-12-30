"""运行记录进程资源，使用独立风场、角色密钥与消息主题。"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import threading
import time
from collections.abc import Callable, Coroutine, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from nats.aio.client import Client

from core.application import records
from core.configuration.record_catalog import Catalog, Task
from core.infrastructure.record_sender import Sender

_LOG = logging.getLogger(__name__)


def key(role: str) -> bytes:
    secret = os.environ["WIND_HUB_RECORD_KEY_" + role.upper().replace("-", "_")].encode()
    if len(secret) < 32:
        raise ValueError("记录密钥长度不足")
    return secret


def topic(farm: str, role: str) -> str:
    return f"wh.records.{farm}.{role}"


def verified(message: bytes, subject: str, secret: bytes) -> bytes:
    body = message[32:]
    if not hmac.compare_digest(
        message[:32], hmac.digest(secret, subject.encode() + body, "sha256")
    ):
        raise ValueError("记录签名无效")
    return body


async def connect() -> Client:
    nc = Client()
    try:
        await nc.connect(
            os.environ["WIND_HUB_RECORD_NATS"], allow_reconnect=False, connect_timeout=1
        )
        return nc
    except BaseException:
        await nc.close()
        raise


class Producer:
    """仅后台发送循环持有 NATS 连接。"""

    def __init__(self, farm: str, task: Task, folder: Path, instance: str) -> None:
        self.devices = task.devices
        self.axes = task.axes
        self.points = {name: i for i, name in enumerate(task.points)}
        self.subject = topic(farm, task.role)
        self.secret = key(task.role)
        self.nc: Client | None = None
        self.guard = asyncio.Lock()
        self.sender = Sender(
            task.layout(),
            self.publish,
            folder / f"{self.subject}.{task.task}.{instance}.pending",
            limit=task.limit,
            capacity=task.capacity,
            ttl=task.ttl,
        )
        self.sender.shutdown = self.close

    def report(self, instance: str) -> None:
        root = os.getenv("WIND_HUB_RECORD_STATUS")
        if not root:
            return
        sender = self.sender
        with sender.lock:
            data = dict(sender.count)
            data.update(backlog=sender.items, queued_bytes=sender.size)
        try:
            tmp = Path(root) / (instance + ".tmp")
            tmp.write_text(
                json.dumps(
                    {
                        "instance": instance,
                        "observed": int(time.time()),
                        "counts": data,
                        "last_error": sender.last_error,
                        "snapshot_errors": sum(records.ERRORS.values()),
                    }
                )
            )
            tmp.replace(Path(root) / (instance + ".json"))
        except OSError:
            sender.count["monitor_failed"] += 1

    def submit(self, start: int, values: tuple[Any, ...], rid: int | None = None) -> None:
        self.sender.offer(start, time.time_ns() // 1000, values, rid)

    async def close(self) -> None:
        if self.nc:
            await self.nc.close()

    async def publish(self, data: bytes) -> None:
        async with self.guard:
            if self.nc is None or not self.nc.is_connected:
                await self.close()
                self.nc = await connect()
        message = hmac.digest(self.secret, self.subject.encode() + data, "sha256") + data
        await self.nc.jetstream().publish(
            self.subject,
            message,
            timeout=0.7,
            headers={"Nats-Msg-Id": hashlib.sha256(message).hexdigest()},
        )


@contextmanager
def producing(role: str, instance: str = "main") -> Iterator[None]:
    """未配置时不创建线程。配置或连接异常仅关闭记录。"""
    root = os.getenv("WIND_HUB_RECORD_CATALOG")
    if not root:
        yield
        return
    stop = threading.Event()

    def monitor() -> None:
        active: Producer | None = None
        previous: Task | None = None
        marker: tuple[int, int] | None = None
        path = Path(root)
        report_at = 0.0
        try:
            while not stop.is_set():
                try:
                    stat = (path / "tasks.json").stat()
                    current = (stat.st_ino, stat.st_mtime_ns)
                    if current != marker:
                        catalog = Catalog.load(path)
                        task = next(
                            (t for t in catalog.tasks if t.role == role and t.enabled), None
                        )
                        if task != previous:
                            records.bind(None)
                            if active:
                                active.sender.close()
                                if active.sender.thread.is_alive():
                                    raise TimeoutError("交接未完成")
                                active = None
                            previous = None
                            if task:
                                active = Producer(
                                    catalog.farm,
                                    task,
                                    Path(os.environ["WIND_HUB_RECORD_DIRECTORY"]),
                                    instance,
                                )
                                active.sender.thread.start()
                                records.bind(active)
                            previous = task
                        marker = current
                    if active and time.monotonic() >= report_at:
                        active.report(instance)
                        report_at = time.monotonic() + 5
                    if active and not active.sender.thread.is_alive():
                        records.bind(None)
                        previous = None
                        marker = None
                except Exception as exc:
                    if not isinstance(exc, FileNotFoundError):
                        _LOG.warning("记录配置异常 %s", type(exc).__name__)
                    records.bind(None)
                    marker = None
                    previous = None
                stop.wait(1)
        finally:
            records.bind(None)
            if active:
                active.sender.close()

    worker = threading.Thread(target=monitor, daemon=True, name="record-settings")
    try:
        worker.start()
    except RuntimeError:
        _LOG.exception("记录线程不可用")
        yield
        return
    try:
        yield
    finally:
        stop.set()
        worker.join(2.5)


@contextmanager
def background(run: Callable[[Path, Catalog], Coroutine[Any, Any, None]]) -> Iterator[None]:
    """代理故障在独立线程内退避，取消时释放订阅。"""
    stop = threading.Event()
    root = os.getenv("WIND_HUB_RECORD_CATALOG")

    async def run_once(path: Path) -> None:
        marker = (path / "tasks.json").stat().st_mtime_ns
        task = asyncio.create_task(run(path, Catalog.load(path)))
        try:
            while not task.done() and not stop.is_set():
                await asyncio.sleep(0.5)
                if (path / "tasks.json").stat().st_mtime_ns != marker:
                    break
            if task.done():
                task.result()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    def supervise(path: Path) -> None:
        # 每次重启独占事件循环，关闭时一并取消驱动残留的重试任务。
        while not stop.is_set():
            try:
                asyncio.run(run_once(path))
            except Exception as exc:
                _LOG.warning("记录通道异常 %s", type(exc).__name__)
                stop.wait(1)

    worker = None
    if root:
        worker = threading.Thread(
            target=supervise, args=(Path(root),), daemon=True, name="records-channel"
        )
        try:
            worker.start()
        except RuntimeError:
            _LOG.exception("记录通道线程不可用")
            worker = None
    try:
        yield
    finally:
        stop.set()
        if worker:
            worker.join(2)
