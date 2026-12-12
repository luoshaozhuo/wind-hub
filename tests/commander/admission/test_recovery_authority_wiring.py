"""恢复权威只在完整、受信的配置下装配；禁止默认清理 UNKNOWN。"""

from __future__ import annotations

import json
import ssl
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from commander import main as commander_main
from commander.infrastructure.adapters.outbound import recovery_authority

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


@pytest.fixture(autouse=True)
def _clear_recovery_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in commander_main._RECOVERY_ENV:
        monkeypatch.delenv(key, raising=False)


def test_recovery_disabled_by_default_and_partial_configuration_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert commander_main._recovery_settings() is None
    monkeypatch.setenv("WIND_HUB_COMMANDER_RECOVERY_AUTHORITY_URL", "https://authority:443/fence")
    with pytest.raises(ValueError, match="incomplete"):
        commander_main._recovery_settings()


def test_complete_configuration_requires_trust_files_and_separate_recovery_role(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    paths = tuple(tmp_path / name for name in ("ca.pem", "client.pem", "client.key"))
    for path in paths:
        path.write_text("fixture", encoding="utf-8")
    values = (
        "https://authority:443/recover",
        *(str(path) for path in paths),
        "a" * 40,
        "r" * 40,
    )
    for key, value in zip(commander_main._RECOVERY_ENV, values, strict=True):
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("WIND_HUB_COMMANDER_CLI_TOKEN", "c" * 40)
    monkeypatch.setenv("WIND_HUB_COMMANDER_GATEWAY_TOKEN", "g" * 40)
    monkeypatch.delenv("WIND_HUB_COMMANDER_ENERGY_MANAGER_TOKEN", raising=False)
    assert commander_main._recovery_settings() == (values[0], *paths, values[4])
    disabled = commander_main._permissions()
    assert all("recover" not in grants for _, grants in disabled.values())
    enabled = commander_main._permissions(recovery_enabled=True)
    assert enabled["r" * 40] == ("recovery_operator", frozenset({"recover"}))
    assert enabled["g" * 40][1] == frozenset({"query", "control"})
    assert enabled["c" * 40][1] == frozenset({"query", "reload"})
    with pytest.raises(ValueError, match="unique"):
        monkeypatch.setenv("WIND_HUB_COMMANDER_RECOVERY_OPERATOR_TOKEN", "g" * 40)
        commander_main._permissions(recovery_enabled=True)


def test_missing_recovery_certificate_is_not_silently_ignored(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    names = tuple(tmp_path / name for name in ("ca.pem", "client.pem", "client.key"))
    for path in names[:2]:
        path.write_text("fixture", encoding="utf-8")
    values = (
        "https://authority:443/recover",
        *(str(path) for path in names),
        "a" * 40,
        "r" * 40,
    )
    for name, value in zip(commander_main._RECOVERY_ENV, values, strict=True):
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match="regular absolute files"):
        commander_main._recovery_settings()


async def test_external_fencing_request_is_authenticated_and_identity_bound(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """替身只测试 HTTPS Client 请求契约，不假装具备外部物理隔离。"""
    sent: list[dict[str, Any]] = []

    class TLSContext:
        check_hostname = True
        verify_mode = ssl.CERT_REQUIRED

        def load_cert_chain(self, _certificate: str, _key: str) -> None:
            pass

    monkeypatch.setattr(recovery_authority.ssl, "create_default_context", lambda **_: TLSContext())

    class Connection:
        def __init__(self, host: str, port: int, **_kwargs: Any) -> None:
            assert (host, port) == ("authority", 443)

        def request(self, method: str, path: str, *, body: bytes, headers: dict[str, str]) -> None:
            sent.append(
                {
                    "method": method,
                    "path": path,
                    "payload": json.loads(body),
                    "authorization": headers["Authorization"],
                }
            )

        def getresponse(self) -> Any:
            result = {
                "isolated": True,
                "fencing_enforced": True,
                "revoked": False,
                "fencing_epoch": 2,
                "device_id": "D01",
                "config_revision": "hash",
                "new_instance": "instance",
                "old_instance": "old-instance",
                "caller_id": "recovery_operator",
                "request_id": "req-1",
                "token_id": "verified",
                "expires_at": (datetime.now(UTC) + timedelta(minutes=1)).isoformat(),
            }
            return type(
                "Response",
                (),
                {
                    "status": 200,
                    "read": lambda _self, _size: json.dumps(result).encode(),
                },
            )()

        def close(self) -> None:
            pass

    monkeypatch.setattr(recovery_authority.http.client, "HTTPSConnection", Connection)
    client = recovery_authority.IsolationAuthorityClient(
        url="https://authority/recover",
        ca_cert=tmp_path / "ca.pem",
        client_cert=tmp_path / "client.pem",
        client_key=tmp_path / "client.key",
        instance_id="instance",
        bearer_token="a" * 40,
    )
    proof = await client.verify_and_fence(
        device_id="D01",
        revision="hash",
        caller_id="recovery_operator",
        request_id="req-1",
        attestation=b"opaque",
    )
    assert proof.fencing_epoch == 2
    assert proof.new_instance == "instance"
    assert len(sent) == 1
    assert sent[0]["authorization"] == "Bearer " + "a" * 40
    assert sent[0]["method"] == "POST" and sent[0]["path"] == "/recover"
    assert sent[0]["payload"]["device_id"] == "D01"
    assert sent[0]["payload"]["request_id"] == "req-1"
