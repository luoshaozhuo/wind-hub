"""启动失败不得遗留 Kafka 消费者或 TDengine 连接。"""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import grpc
import pytest

from storage_service import main as storage
from tests.storage_service.config_factory import build_storage_config

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.parametrize("failure", ["farm", "bind", "cancel"])
async def test_storage_boot_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, failure: str
) -> None:
    """同一数据目录再次进入启动路径，逐次检查资源所有权。"""
    loop = asyncio.get_running_loop()
    monkeypatch.setattr(loop, "add_signal_handler", MagicMock())
    monkeypatch.setenv("WIND_HUB_STORAGE_CURSOR_SECRET", "s" * 32)
    monkeypatch.setattr(storage, "RuntimeBootstrap", MagicMock())
    monkeypatch.setattr(storage, "get_runtime_config", AsyncMock(return_value=MagicMock()))
    monkeypatch.setattr(
        storage,
        "current_storage_config",
        MagicMock(return_value=(build_storage_config(), MagicMock(farms=("farm",)), tmp_path)),
    )
    for name in (
        "CurrentStorageResolver",
        "_reload_manager",
        "StorageServicer",
        "StorageCommonService",
        "AuthorizationPolicy",
        "NativeTDengineBackup",
    ):
        monkeypatch.setattr(storage, name, MagicMock())
    backend = AsyncMock()
    consumer = MagicMock(stop=AsyncMock())
    jobs = MagicMock(close=AsyncMock())
    factory = MagicMock(return_value=consumer)
    monkeypatch.setattr(storage, "TDengineBackend", MagicMock(return_value=backend))
    monkeypatch.setattr(storage, "KafkaStorageConsumer", factory)
    monkeypatch.setattr(storage, "AsyncStorageTasks", MagicMock(return_value=jobs))
    periods = AsyncMock()
    monkeypatch.setattr(storage, "resolve_periods", periods)
    server = MagicMock(start=AsyncMock(side_effect=asyncio.CancelledError))
    monkeypatch.setattr(grpc.aio, "server", MagicMock(return_value=server))
    if failure == "farm":
        periods.side_effect = RuntimeError("trace farm not provisioned")
    server.add_insecure_port.return_value = 0 if failure == "bind" else 50123
    for attempt in (1, 2):
        with pytest.raises(
            asyncio.CancelledError if failure == "cancel" else RuntimeError,
            match={"farm": "trace farm", "bind": "bind failed", "cancel": "^$"}[failure],
        ):
            await storage.serve()
        assert backend.close.await_count == attempt
        assert factory.call_count == (0 if failure == "farm" else attempt)
        assert consumer.stop.await_count == jobs.close.await_count == factory.call_count
