"""验证 CLI 与真实 Configuration 的备份恢复边界，名称解析和业务端使用契约替身。"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from pathlib import Path
from typing import Any

import grpc
import pytest
from typer.testing import CliRunner

from cli.main import app
from configuration_service.infrastructure.adapters.inbound.server import ConfigurationRpcService
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as business
from contracts import configuration_pb2 as config
from contracts import configuration_pb2_grpc as configuration

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]
_SEED = Path(__file__).resolve().parents[2] / "deploy" / "windhub_configuration.sqlite3"
_SERVICE = "storage-main"
_NAME = "configuration:50051"
_TOKEN = "isolated-configuration-test-admin-0001"


class _Target(business.CommonServiceServicer):
    """业务契约替身只在收到明确 Reload 请求后读取配置。"""

    def __init__(self, source: configuration.ConfigurationServiceStub) -> None:
        self.source = source
        self.active = self.read_hash()
        self.reloads = 0

    def read_hash(self) -> str:
        request = config.GetServiceRuntimeConfigRequest(
            service_id=_SERVICE, service_type=config.SERVICE_STORAGE
        )
        return self.source.GetServiceRuntimeConfig(request, timeout=5).config_hash

    def GetServiceInfo(self, request: Any, context: Any) -> Any:  # noqa: N802
        return common.GetServiceInfoResponse(service_id=_SERVICE)

    def GetConfig(self, request: Any, context: Any) -> Any:  # noqa: N802
        return common.GetConfigResponse(config_hash=self.active)

    def GetServiceStatus(self, request: Any, context: Any) -> Any:  # noqa: N802
        return common.GetServiceStatusResponse(
            runtime_state=common.RUNTIME_READY, config_hash=self.active
        )

    def ReloadConfig(self, request: Any, context: Any) -> Any:  # noqa: N802
        self.reloads += 1
        self.active = self.read_hash()
        return common.ReloadConfigResponse(result=common.RELOAD_APPLIED, config_hash=self.active)


def test_restore_preserves_active_hash_until_reload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """模拟名称失效及换址，跨两个独立 SQLite 副本验证恢复和显式加载。"""
    runner = CliRunner()
    monkeypatch.setenv("CONFIGURATION_ENDPOINT", _NAME)
    monkeypatch.setenv("WIND_HUB_CONFIGURATION_ADMIN_TOKEN", _TOKEN)
    monkeypatch.setenv("TEST_SERVICE_TOKEN", "isolated-service-test-token-000000001")

    def invoke(*args: str) -> dict[str, Any]:
        result = runner.invoke(app, ["config", *args])
        assert result.exit_code == 0, result.exception
        return json.loads(result.stdout)

    with ExitStack() as stack:
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=6))

        def start(server: grpc.Server, host: str) -> str:
            port = server.add_insecure_port(f"{host}:0")
            assert port > 0
            server.start()
            stack.callback(lambda: server.stop(0).wait(timeout=5))
            return f"{host}:{port}"

        def source(host: str, group: str) -> str:
            database = tmp_path / f"{group}.sqlite3"
            shutil.copyfile(_SEED, database)
            with closing(sqlite3.connect(database)) as connection:
                changed = connection.execute(
                    "UPDATE serv_storage SET kafka_group_id=? WHERE id=?",
                    (group, _SERVICE),
                )
                assert changed.rowcount == 1
                connection.commit()
            server = grpc.server(pool)
            configuration.add_ConfigurationServiceServicer_to_server(
                ConfigurationRpcService(database, _TOKEN), server
            )
            return start(server, host)

        original = source("127.0.0.1", "group-old")
        replacement = source("127.0.0.2", "group-new")
        channel = stack.enter_context(grpc.insecure_channel(replacement))
        target = _Target(configuration.ConfigurationServiceStub(channel))
        server = grpc.server(pool)
        business.add_CommonServiceServicer_to_server(target, server)
        endpoint = start(server, "127.0.0.1")
        peer = business.CommonServiceStub(stack.enter_context(grpc.insecure_channel(endpoint)))

        def check_active(expected: str, calls: int) -> None:
            status = peer.GetServiceStatus(common.Empty(), timeout=5)
            assert status.runtime_state == common.RUNTIME_READY
            assert peer.GetConfig(common.Empty(), timeout=5).config_hash == expected
            assert status.config_hash == expected
            assert target.reloads == calls

        connect = grpc.aio.insecure_channel
        resolved: str | None = original
        attempts: list[str] = []

        def resolve(address: str, **kwargs: Any) -> grpc.aio.Channel:
            attempts.append(address)
            if address == endpoint:
                return connect(endpoint, **kwargs)
            assert address == _NAME
            if resolved is None:
                raise OSError("configuration name unavailable")
            return connect(resolved, **kwargs)

        monkeypatch.setattr(grpc.aio, "insecure_channel", resolve)
        runtime = ("runtime", _SERVICE, "storage")
        old = invoke(*runtime)["config_hash"]
        backup = tmp_path / "backup.sqlite3"
        exported = invoke("export", "--output", str(backup))
        assert hashlib.sha256(backup.read_bytes()).hexdigest() == exported["sha256"]
        with closing(sqlite3.connect(backup)) as connection:
            assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)

        resolved = None
        attempts.clear()
        failed = runner.invoke(app, ["config", *runtime])
        assert failed.exit_code != 0
        assert "configuration name unavailable" in failed.output
        assert attempts == [_NAME]
        resolved = replacement
        current = invoke(*runtime)["config_hash"]
        assert old and current and old != current
        check_active(current, 0)

        invalid = tmp_path / "broken.sqlite3"
        invalid.write_bytes(backup.read_bytes()[:100])
        rejected = runner.invoke(app, ["config", "restore", "--source", str(invalid), "--yes"])
        assert rejected.exit_code != 0
        assert invoke(*runtime)["config_hash"] == current
        check_active(current, 0)
        attempts.clear()
        assert invoke("restore", "--source", str(backup), "--yes")["restored"]
        assert attempts == [_NAME]
        assert invoke(*runtime)["config_hash"] == target.read_hash() == old
        check_active(current, 0)
        reply = invoke(
            "reload", _SERVICE, "--endpoint", endpoint, "--token-env", "TEST_SERVICE_TOKEN"
        )
        assert reply["result"] == "RELOAD_APPLIED"
        assert reply["config_hash"] == old
        check_active(old, 1)
