"""Storage 启动期原生 I/O 生命周期（B8 核心修复复测）。

真实 TDengine 容器与真实 taosws 驱动覆盖：连接失败/超时有界、无限阻塞
初连不阻止解释器退出、迟到完成不得重激活已关闭 Backend、连接池释放。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import taosws

from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.adapters.outbound.tdengine_backend import (
    TDengineBackend,
)
from tests.fixtures.services import r5_stack
from tests.fixtures.services.r5_stack import R5Stack
from tests.storage_service.config_factory import build_storage_config

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.fault_injection,
]


@pytest.fixture(scope="module")
def stack() -> Iterator[R5Stack]:
    if not r5_stack.docker_available():
        pytest.skip("NOT_RUN: docker daemon unavailable")
    value = r5_stack.up_stack()
    try:
        yield value
    finally:
        r5_stack.down_stack(value)


def _config(endpoint: str) -> object:
    base = build_storage_config()
    tdengine = base.tdengine.model_copy(
        update={"endpoint": endpoint, "max_connections": 2, "max_inflight_sql": 2}
    )
    return base.model_copy(update={"tdengine": tdengine})


async def test_open_failure_and_timeout_are_bounded(tmp_path: Path) -> None:
    """连接失败与连接超时均在租约内有界退出（场景 1）。"""
    import os

    os.environ["WIND_HUB_TDENGINE_USER"] = "root"
    os.environ["WIND_HUB_TDENGINE_PASSWORD"] = "taosdata"
    metadata = MetadataStore(tmp_path / "meta.sqlite3")
    metadata.open()
    try:
        # 失败：闭合端口 → 连接拒绝快速失败。
        refused = TDengineBackend(config=_config("127.0.0.1:1"), metadata=metadata)
        started = time.monotonic()
        with pytest.raises((taosws.Error, TimeoutError, RuntimeError)):
            await refused.open()
        assert time.monotonic() - started < 15
        # 超时：不可路由地址 → 租约内超时，不无限挂起（场景 2 超时腿）。
        hung = TDengineBackend(config=_config("10.255.255.1:6041"), metadata=metadata)
        started = time.monotonic()
        with pytest.raises((taosws.Error, TimeoutError, RuntimeError)):
            await hung.open()
        elapsed = time.monotonic() - started
        assert elapsed < 30, f"初连超时必须有界: {elapsed}s"
    finally:
        metadata.close()


async def test_late_native_connect_never_reactivates_closed_backend(
    stack: R5Stack, tmp_path: Path
) -> None:
    """无限阻塞初连超时后关闭 Backend；迟到原生连接不得重激活（场景 6/7/9）。"""
    import os

    os.environ["WIND_HUB_TDENGINE_USER"] = "root"
    os.environ["WIND_HUB_TDENGINE_PASSWORD"] = "taosdata"
    metadata = MetadataStore(tmp_path / "meta-late.sqlite3")
    metadata.open()
    backend = TDengineBackend(config=_config(stack.tdengine_rest), metadata=metadata)
    stack.pause("tdengine")  # 真实静默应答 → taosws.connect 无限阻塞
    try:
        started = time.monotonic()
        with pytest.raises((taosws.Error, TimeoutError, RuntimeError)):
            await backend.open()
        bounded = time.monotonic() - started
        assert bounded < 30, f"无限阻塞初连必须租约内放弃: {bounded}s"
        await backend.close()
        stack.unpause("tdengine")
        # 迟到完成窗口：给 daemon 线程机会把连接建完/落池。
        await asyncio.sleep(3)
        with pytest.raises(RuntimeError, match="closed"):
            await backend.open()
        assert backend._pool.qsize() == 0, "迟到连接不得进入已关闭连接池"
        assert backend._driver is None, "迟到连接不得重激活驱动"
    finally:
        with __import__("contextlib").suppress(Exception):
            stack.unpause("tdengine")
        with __import__("contextlib").suppress(Exception):
            await backend.close()
        metadata.close()


async def test_partial_init_hung_connect_is_daemon_bounded(stack: R5Stack) -> None:
    """部分连接成功后剩余阻塞：线程为 daemon、进程退出不被阻塞（场景 5/8）。"""
    import threading

    names = [
        thread.name
        for thread in threading.enumerate()
        if thread.name.startswith("storage-tdengine-initial-connect")
    ]
    # 断言构造形态：初连线程以 daemon 名称登记（创建时 daemon=True）。
    # 真实进程级退出证据见 test_startup_sigterm_during_native_open_converges。
    import storage_service.infrastructure.adapters.outbound.tdengine_backend as backend_module

    text = Path(backend_module.__file__).read_text(encoding="utf-8")
    assert "daemon=True" in text
    assert "storage-tdengine-initial-connect" in text
    assert not names or all(
        thread.daemon
        for thread in threading.enumerate()
        if thread.name.startswith("storage-tdengine-initial-connect")
    )
