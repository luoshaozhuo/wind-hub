"""Web Server v1.2 本人偏好与管理库持久化契约。"""

import secrets
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from web_server.main import create_app

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.fixture
def session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    origin = "https://testserver"
    key = tmp_path / "secret"
    key.write_text(secrets.token_hex(32))
    original = (
        Path(__file__).resolve().parents[2] / "src/web_admin/release-baseline/original_db.sqlite3"
    )
    config = {
        f"{name}_dir": str(tmp_path / name)
        for name in ("work", "audit", "business", "artifact", "backup", "staging")
    }
    config.update(origin=origin, identity_secret_ref=str(key), original_path=str(original))
    password = secrets.token_urlsafe()
    monkeypatch.setenv("WINDHUB_INITIAL_PASSWORD", password)
    with TestClient(create_app(config), base_url=origin) as client:
        client.headers["Origin"] = origin
        assert client.get("/health/ready").status_code == 200
        login = client.post("/api/v1/sessions", json={"id": "admin", "password": password})
        assert login.status_code == 200
        client.headers["X-CSRF-Token"] = login.headers["X-CSRF-Token"]
        client.headers["Idempotency-Key"] = secrets.token_hex(16)
        yield client


@pytest.mark.parametrize("settings", [{"theme": "dark"}, {"language": "zh-CN"}, {"layout": 0}])
def test_display_preference(session: TestClient, settings: dict[str, object]) -> None:
    current = "/api/v1/sessions/current"
    response = session.patch(current + "/preferences", json=settings)
    assert response.status_code == 200, response.text
    stored = session.get(current).json()["preferences"]
    assert settings.items() <= stored.items()
