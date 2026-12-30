"""独立时序诊断入口，不参与控制业务交付。"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any
from uuid import uuid4

from core.infrastructure.timing_stream import Mark, TimingPublisher

_LOG = logging.getLogger(__name__)


class ControlArchive:
    """Keep source clocks and immutable evidence keys across transport retries."""

    def __init__(self, role: str, farm: str) -> None:
        self.role = role
        self.mode = os.getenv("WIND_HUB_TRACE_MODE", "basic")
        if self.mode not in ("basic", "full", "incident", "off"):
            _LOG.warning("Unknown diagnostic mode, timing disabled")
            self.mode = "off"
        self.diagnostics = TimingPublisher(role, farm, self.mode)
        self._enabled = False
        self.farm = farm
        self.instance = uuid4().hex

    def start(self) -> None:
        """启用时在控制循环之外启动唯一发送任务。"""
        if self.diagnostics.start():
            self._enabled = True
            _active[asyncio.get_running_loop(), self.role] = self

    @property
    def timing_enabled(self) -> bool:
        """使上游可跳过关闭状态下的详细输入组装。"""
        return self._enabled

    def timing(
        self,
        *,
        device: str,
        signal: str,
        at: int,
        detail: dict[str, Any],
        revision: str,
        cycle: str = "",
        request: str = "",
        command: str = "",
        verbose: bool = False,
        abnormal: bool = False,
    ) -> None:
        """只提交当前阶段的字段快照，所有编码与传输在后台执行。"""
        if not self._enabled or (verbose and self.mode == "basic"):
            return
        self.diagnostics.offer(
            Mark(
                device, signal, at, revision, cycle, request, command, detail.copy(), time.time_ns()
            ),
            verbose,
            abnormal,
        )

    async def close(self) -> None:
        """Bound shutdown even when the archive is unreachable."""
        key = (asyncio.get_running_loop(), self.role)
        if _active.get(key) is self:
            del _active[key]
        self._enabled = False
        await self.diagnostics.close()


_active: dict[tuple[asyncio.AbstractEventLoop, str], ControlArchive] = {}


def timing_sink(role: str) -> ControlArchive | None:
    """同进程同事件循环内，仅按生产角色取得独立授权的记录器。"""
    return _active.get((asyncio.get_running_loop(), role)) if _active else None


def start_timing(role: str, farm: str = "") -> ControlArchive | None:
    """仅对显式配置独立生产者凭据的适配器打开追溯。"""
    if not os.getenv("WIND_HUB_TRACE_NATS") or os.getenv("WIND_HUB_TRACE_MODE") == "off":
        return None
    scope = farm or os.getenv("WIND_HUB_TRACE_FARM_ID", "")
    archive = ControlArchive(role, scope)
    archive.start()
    return archive if archive._enabled else None
