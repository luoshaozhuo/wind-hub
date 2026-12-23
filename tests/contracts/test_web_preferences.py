"""Web Server v1.2 本人偏好与管理库持久化契约。"""

import secrets
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from web_server.main import create_app

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.fixture
def initial_password() -> str:
    return secrets.token_urlsafe()


@pytest.fixture
def session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, initial_password: str
) -> Iterator[TestClient]:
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
    password = initial_password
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


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"layout": None},
        {"layout": False},
        {"layout": -1},
        {"layout": 5},
        {"language": "ZH_CN"},
        {"language": None},
        {"theme": "blue"},
        {"theme": "dark", "farm_id": None},
        {"extra": 0},
    ],
)
def test_reject_invalid_display_update(session: TestClient, settings: dict[str, object]) -> None:
    current = "/api/v1/sessions/current"
    before = session.get(current).json()["preferences"]
    assert session.patch(current + "/preferences", json=settings).status_code == 400
    assert session.get(current).json()["preferences"] == before


def test_preference_merge_and_farm_clear(session: TestClient) -> None:
    current = "/api/v1/sessions/current"
    path = current + "/preferences"
    display = {"theme": "light", "language": "zh-CN"}
    assert session.patch(path, json=display).status_code == 200
    for layout in range(5):
        session.headers["Idempotency-Key"] = secrets.token_hex(16)
        assert session.patch(path, json={"layout": layout}).status_code == 200
        assert session.patch(path, json={"layout": layout}).status_code == 200
        assert (display | {"layout": layout}).items() <= session.get(current).json()[
            "preferences"
        ].items()
    session.headers["Idempotency-Key"] = secrets.token_hex(16)
    assert session.put(current + "/farm", json={"farm_id": None}).status_code == 200
    assert session.get(current).json()["preferences"].get("farm_id") is None
    session.headers["Idempotency-Key"] = secrets.token_hex(16)
    del session.headers["X-CSRF-Token"]
    assert session.patch(path, json={"theme": "dark"}).status_code == 403


def test_operation_replay_checks_grant_snapshot(session: TestClient) -> None:
    """相同请求在撤权后不能凭旧操作编号取得历史成功回执。"""
    url = "/api/v1/sessions/current/preferences"
    payload = {"theme": "dark"}
    first = session.patch(url, json=payload)
    assert first.status_code == 200
    assert session.patch(url, json=payload).json() == first.json()
    assert session.patch(url, json={"theme": "light"}).status_code == 409
    db = session.app.state.db
    with db:
        db.execute(
            "UPDATE domain_grant SET role_id='只读用户' WHERE user_id='admin' AND domain='web'"
        )
    assert session.patch(url, json=payload).status_code == 403


def test_alarm_gap_and_hysteresis() -> None:
    from web_server.domain.services.alarms import transition

    policy = {"inputs": ["x"], "spec": {"high": 10, "hysteresis": 2, "assert_ms": 5, "clear_ms": 3}}
    state: dict[str, object] = {}
    assert transition(policy, {"x": 11}, False, 0, state) is None
    assert transition(policy, {}, False, 4, state) is None
    assert transition(policy, {"x": 12}, False, 5, state) is None
    assert transition(policy, {"x": 12}, False, 10, state) == (True, [12])
    assert transition(policy, {"x": 9}, True, 11, state) is None
    assert transition(policy, {"x": 8}, True, 12, state) is None
    assert transition(policy, {"x": 7}, True, 15, state) == (False, [7])


def test_remote_read_rechecks_revocation(
    session: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """远端等待期间允许注销，已撤销的会话不能取得迟到的响应。"""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from web_server.infrastructure.adapters.inbound import energy

    entered = Event()
    release = Event()

    def remote(*args: object) -> dict[str, object]:
        entered.set()
        assert release.wait(8)
        return {"state": "RUNNING"}

    monkeypatch.setattr(energy, "binding", lambda *_: {})
    monkeypatch.setattr(energy, "call_data", remote)
    monkeypatch.setattr(energy, "status", lambda row: row)
    with ThreadPoolExecutor(max_workers=2) as pool:
        query = pool.submit(session.get, "/api/v1/trials/trial1?farm_id=farm")
        try:
            assert entered.wait(5)
            logout = pool.submit(session.delete, "/api/v1/sessions/current")
            assert logout.result(timeout=4).is_success
        finally:
            release.set()
        assert query.result(timeout=5).status_code == 401


def test_runtime_read_does_not_serialize_sessions(
    session: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """等到另一个会话查询完成才允许远端返回，避免用固定睡眠判定。"""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from web_server.infrastructure.adapters.inbound import runtime

    entered, release = Event(), Event()

    def slow(*args: object) -> list[object]:
        entered.set()
        assert release.wait(6)
        return []

    monkeypatch.setattr(runtime, "states", slow)
    base = session.get("/api/v1/project").json()["base_digest"]
    with ThreadPoolExecutor(2) as pool:
        pending = pool.submit(
            session.get,
            "/api/v1/admin/runtime/tasks",
            params={"farm": "f", "table": "t", "hash": base},
        )
        try:
            assert entered.wait(3)
            assert pool.submit(session.get, "/api/v1/sessions/current").result(3).status_code == 200
        finally:
            release.set()
        assert pending.result(3).status_code == 200


@pytest.mark.parametrize(("change", "expected"), [("none", 200), ("owner", 409), ("revoke", 401)])
def test_command_wait_releases_lock_and_rechecks_owner(
    session: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
    expected: int,
    initial_password: str,
) -> None:
    """远端等待期间另一独立会话仍可访问，归属变化时拒绝旧结果。"""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from web_server.infrastructure.adapters.inbound import runtime

    first = dict(session.cookies)
    calls = []
    session.cookies.clear()
    second = session.post("/api/v1/sessions", json={"id": "admin", "password": initial_password})
    assert second.status_code == 200 and dict(session.cookies) != first
    state = session.app.state
    state.config["bindings"] = {"f": [{"id": "svc", "service": "commander"}]}
    with state.db as db:
        db.execute(
            "INSERT INTO operation VALUES(?,?,?,?,?,?,?,?,NULL)",
            ("web", "op", "admin", "POST /api/v1/commands", "f", "abc", "pending", 1),
        )
        db.execute(
            "INSERT INTO operation_item VALUES(?,?,?,?,?,?,?,?)",
            ("web", "op", "command", "device", "request", "svc", "pending", b"cmd"),
        )
    entered, release = Event(), Event()

    def slow(target: dict[str, object], key: str) -> dict[str, str]:
        calls.append(key)
        assert target["id"] == "svc" and key == "cmd"
        entered.set()
        assert release.wait(6)
        return {"command_id": key, "device_id": "device", "outcome": "accepted"}

    monkeypatch.setattr(runtime, "fetch_command_result", slow)
    with ThreadPoolExecutor(2) as pool:
        pending = pool.submit(
            session.get,
            "/api/v1/commands/cmd",
            params={"farm_id": "f"},
            headers={"cookie": "; ".join(f"{k}={v}" for k, v in first.items())},
        )
        try:
            assert entered.wait(3)
            assert pool.submit(session.get, "/api/v1/sessions/current").result(3).status_code == 200
            if change == "revoke":
                revoked = pool.submit(
                    session.delete,
                    "/api/v1/sessions/current",
                    headers={"cookie": "; ".join(f"{k}={v}" for k, v in first.items())},
                )
                assert revoked.result(3).is_success
            if change == "owner":
                with state.db as db:
                    db.execute("UPDATE operation_item SET target='other' WHERE op_id='op'")
        finally:
            release.set()
        result = pending.result(3)
        assert calls == ["cmd"]
        assert result.status_code == expected, result.text
        if expected == 200:
            assert result.json()["command_id"] == "cmd"


@pytest.mark.parametrize("path", ["/sessions/current", "/users", "/roles"])
def test_snapshot_requires_live_session_at_return(
    session: TestClient, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    from fastapi import Request

    from web_server.infrastructure.adapters.inbound import access

    original = access.snapshot

    def revoke_after_read(request: Request) -> None:
        original(request)
        with request.app.state.db as db:
            assert (
                db.execute(
                    "UPDATE session SET revoked_ms=1 WHERE token_hash=?", (request.state.sid,)
                ).rowcount
                == 1
            )

    monkeypatch.setattr(access, "snapshot", revoke_after_read)
    response = session.get("/api/v1" + path)
    assert response.status_code == 401
    assert "X-CSRF-Token" not in response.headers
    assert set(response.json()) == {"error"}


@pytest.mark.parametrize(
    "scope",
    [
        {"target_ids": []},
        {"target_ids": ["one", "one"]},
        {"target_ids": "one"},
        {"target_ids": ["one"], "farm_id": "other"},
        {"target_ids": ["one"], "window": {"start": "2026-01-01T00:00:00Z"}},
    ],
)
def test_invalid_ee_mutation_is_rejected_before_rpc(
    scope: dict[str, object], monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    from web_server.infrastructure.adapters.inbound import energy

    request = Mock()
    request.url.path = "/api/v1/evaluation-deletions"
    monkeypatch.setattr(energy, "authorize", lambda *_: None)
    monkeypatch.setattr(energy, "evaluator", lambda *_: pytest.fail("invalid range reached RPC"))
    body = {
        "farm_id": "farm",
        "task_id": "tracking",
        "version": "v",
        "scope": {
            "farm_id": "farm",
            "window": {"start": "2026-01-01T00:00:00Z", "end": "2026-01-02T00:00:00Z"},
            "target_scope": "turbine",
            **scope,
        },
    }
    with pytest.raises(energy.RejectedError):
        energy.operation(request, body)
