"""单端点授权失败必须在网络 I/O 前关闭，成功只验证回环 TCP。"""

import asyncio
import json
import os
import socket
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from typer.testing import CliRunner

from cli import network_commands
from cli.main import app

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.fixture
def policy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "tcp.allow"
    monkeypatch.setattr(network_commands, "_POLICY", path)
    monkeypatch.setattr(network_commands, "_POLICY_OWNER", os.geteuid())
    monkeypatch.delenv("WIND_HUB_CLI_SERVICE_TARGETS", raising=False)
    return path


def _invoke(host: str = "127.0.0.1", port: str = "12345", timeout: str = "1"):
    return CliRunner().invoke(app, ["net", "tcp", host, port, "--timeout", timeout])


def test_unauthorized_targets_never_open_a_socket(policy: Path, monkeypatch: pytest.MonkeyPatch):
    connect = AsyncMock(side_effect=AssertionError("unexpected socket"))
    monkeypatch.setattr(asyncio, "open_connection", connect)
    assert _invoke().exit_code == 2
    grant = f"{os.geteuid()} 127.0.0.1 12345\n"
    policy.write_text(grant, encoding="ascii")
    policy.chmod(0o600)
    for host, port, timeout in (
        ("127.0.0.2", "12345", "1"),
        ("localhost", "12345", "1"),
        ("127.0.0.1/24", "12345", "1"),
        ("127.0.0.1", "12346", "1"),
        ("127.0.0.1", "12345", "nan"),
        ("127.0.0.1", "12345", "31"),
        ("127.0.0.1", "12345", "0"),
    ):
        assert _invoke(host, port, timeout).exit_code == 2
    for text in ("", grant + "invalid", f"{os.geteuid() + 1} 127.0.0.1 12345", grant * 4096):
        policy.write_text(text, encoding="ascii")
        assert _invoke().exit_code == 2
    policy.write_text(grant, encoding="ascii")
    policy.chmod(0o622)
    assert _invoke().exit_code == 2
    policy.chmod(0o600)
    with monkeypatch.context() as patch:
        patch.setattr(network_commands, "_POLICY_OWNER", os.geteuid() + 1)
        assert _invoke().exit_code == 2
    real = policy.rename(policy.with_suffix(".real"))
    policy.symlink_to(real)
    assert _invoke().exit_code == 2
    connect.assert_not_called()


def test_authorized_loopback_connect_then_refusal(policy: Path):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = str(listener.getsockname()[1])
        policy.write_text(f"{os.geteuid()} 127.0.0.1 {port}\n", encoding="ascii")
        policy.chmod(0o600)
        refused = _invoke(port=port)
        assert refused.exit_code == 3
        assert json.loads(refused.stdout)["findings"][0]["code"] == "TCP_CONNECT_REFUSED"
        listener.listen(1)
        listener.settimeout(3)
        result = _invoke(port=port)
        assert result.exit_code == 0
        assert json.loads(result.stdout)["findings"][0]["code"] == "TCP_CONNECT_OK"
        connection, _ = listener.accept()
        with connection:
            connection.settimeout(3)
            assert connection.recv(1) == b""


def test_timeout_cancels_pending_connector(policy: Path, monkeypatch: pytest.MonkeyPatch):
    policy.write_text(f"{os.geteuid()} 127.0.0.1 12345\n", encoding="ascii")
    policy.chmod(0o600)
    released = []

    async def pending(*args, **kwargs):
        try:
            await asyncio.Event().wait()
        finally:
            released.append(True)

    monkeypatch.setattr(asyncio, "open_connection", pending)
    result = _invoke(timeout="0.05")
    assert result.exit_code == 3
    assert json.loads(result.stdout)["findings"][0]["code"] == "TCP_CONNECT_TIMEOUT"
    assert released == [True]


def test_cancelled_local_diagnostic_releases_resources_and_rechecks_grant(
    policy: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """模拟用户中止，验证退出码、资源释放和再次执行时重新鉴权。"""
    grant = f"{os.geteuid()} 127.0.0.1 12345"
    policy.write_text(grant, encoding="ascii")
    policy.chmod(0o600)
    finished = []

    async def interrupt(*args, **kwargs):
        try:
            raise KeyboardInterrupt
        finally:
            finished.append(True)

    with monkeypatch.context() as patch:
        patch.setattr(network_commands, "tcp_probe", interrupt)
        assert _invoke().exit_code == 130
        policy.write_text("", encoding="ascii")
        assert _invoke().exit_code == 2
        assert finished == [True]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = str(listener.getsockname()[1])
        listener.listen(1)
        policy.write_text(f"{os.geteuid()} 127.0.0.1 {port}", encoding="ascii")
        assert _invoke(port=port).exit_code == 0
        listener.settimeout(3)
        connection, _ = listener.accept()
        with connection:
            connection.settimeout(3)
            assert connection.recv(1) == b""


def test_registered_service_health(policy: Path) -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.listen(1)
        policy.write_text(f"{os.geteuid()} 127.0.0.1 {port}\n" * 2, encoding="ascii")
        policy.chmod(0o600)
        assert CliRunner().invoke(app, ["net", "health", "--concurrency", "5"]).exit_code == 2
        result = CliRunner().invoke(app, ["net", "health"])
        assert result.exit_code == 0
        assert json.loads(result.stdout)["port"] == port
        listener.settimeout(2)
        connection, _ = listener.accept()
        connection.close()


@pytest.mark.parametrize(
    "options", [["--concurrency", "0"], ["--timeout", "nan"], ["--timeout", "5.1"], []]
)
def test_health_refuses_out_of_policy_batch_before_io(
    policy: Path, monkeypatch: pytest.MonkeyPatch, options: list[str]
) -> None:
    count = 1 if options else 33
    policy.write_text("".join(f"{os.geteuid()} 127.0.0.1 {20000+i}\n" for i in range(count)))
    policy.chmod(0o600)
    probe = AsyncMock()
    monkeypatch.setattr(network_commands, "tcp_probe", probe)
    assert CliRunner().invoke(app, ["net", "health", *options]).exit_code == 2
    probe.assert_not_called()
