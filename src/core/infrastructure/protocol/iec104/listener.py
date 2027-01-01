"""IEC104 本地上送监听句柄。"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from core.application.port.protocol import ListenHandle, ProtocolSampleCallback
from core.application.sample_columns import ColumnCallback, SampleBatchInput, SampleColumns

if TYPE_CHECKING:
    from .driver import IEC104Driver

logger = logging.getLogger(__name__)


class _Listener(ListenHandle):
    def __init__(
        self,
        owner: IEC104Driver,
        point_ids: frozenset[str],
        callback: ProtocolSampleCallback,
        *,
        queue_capacity: int,
    ):
        self.owner = owner
        self.point_ids = point_ids
        self.callback = callback
        self.delivery_lock = asyncio.Lock()
        self.generation = 0
        self.queue: asyncio.Queue[tuple[int, SampleBatchInput]] = asyncio.Queue(
            maxsize=queue_capacity
        )
        self.task = asyncio.create_task(self._run(), name="iec104-listener")
        self.failed = False

    def offer(self, samples: SampleBatchInput) -> None:
        if self.failed or self.task.done():
            return
        filtered = (
            samples
            if isinstance(samples, SampleColumns)
            else tuple(x for x in samples if x.point_id in self.point_ids)
        )
        if not filtered:
            return
        try:
            self.queue.put_nowait((self.generation, filtered))
        except asyncio.QueueFull:
            self.failed = True
            self.owner._listener_fault = True
            self.task.cancel()
            logger.error("IEC104 listener overflow: invalidated to avoid silent data loss")

    async def _run(self) -> None:
        while True:
            try:
                generation, batch = await self.queue.get()
                async with self.delivery_lock:
                    if generation == self.generation:
                        if isinstance(batch, SampleColumns):
                            assert isinstance(self.callback, ColumnCallback)
                            with self.owner._mapping_barrier.callback_scope():
                                await self.callback(batch)
                            continue
                        fresh = tuple(x for x in batch if x.point_id in self.point_ids)
                        if fresh:
                            with self.owner._mapping_barrier.callback_scope():
                                await self.callback(fresh)
            except asyncio.CancelledError:
                raise
            except Exception:
                self.failed = True
                self.owner._listener_fault = True
                logger.exception("IEC104 listener callback failed; listener invalidated")
                return

    async def close(self) -> None:
        self.failed = True
        if asyncio.current_task() is self.task:
            # Listener 回调内关闭自身，不能 await 自己；延后取消并移除路由。
            self.owner._listeners.discard(self)
            asyncio.get_running_loop().call_soon(self.task.cancel)
            return
        if not self.task.done():
            self.task.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(self.task), timeout=5.0)
            except asyncio.CancelledError:
                current_task = asyncio.current_task()
                if current_task is not None and current_task.cancelling():
                    raise
            except TimeoutError:
                raise TimeoutError("IEC104 listener callback failed to stop") from None
        self.owner._listeners.discard(self)
