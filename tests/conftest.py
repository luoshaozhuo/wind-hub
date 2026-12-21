"""Shared pytest fixtures and frozen test scope × objective classification.

Each collected test belongs to one scope (unit, module, cross_module or real e2e)
and one goal (functional, performance or reliability).  The owning test
directory determines scope; existing explicit objective markers take priority,
otherwise the objective directory or functional default determines the goal.
Protocol and actual external-dependency markers remain orthogonal.
Full-chain E2E cannot contain mocked participants and must provide real evidence.
"""

from __future__ import annotations

import importlib.util
from collections.abc import AsyncGenerator, Iterator
from pathlib import Path

import pytest

from tests.fixtures.servers.iec104_server import IEC104MockServer
from tests.fixtures.servers.modbus_server import ModbusMockServer

_TESTS_ROOT = Path(__file__).resolve().parent

_SCOPE_MARKERS = frozenset({"unit", "module", "cross_module", "e2e"})
_OBJECTIVE_MARKERS = frozenset({"functional", "performance", "reliability"})
_PROTOCOL_MARKERS = ("modbus", "ads", "iec104", "redis", "influxdb", "file")


def pytest_sessionstart(session: pytest.Session) -> None:
    """Reject tests accidentally importing production code from another checkout."""
    del session
    expected = (_TESTS_ROOT.parent / "src" / "collector" / "__init__.py").resolve()
    spec = importlib.util.find_spec("collector")
    actual = Path(spec.origin).resolve() if spec is not None and spec.origin else None
    if actual != expected:
        pytest.exit(
            f"wrong Collector source checkout: expected {expected}, got {actual}. "
            "Run with PYTHONPATH=<worktree>/src.",
            returncode=2,
        )


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Apply the frozen scope × objective matrix without inferring real E2E.

    Must run before pytest's own ``-m`` deselection (tryfirst): inferred
    scope/objective markers have to exist by the time marker expressions are
    evaluated, otherwise every test relying on inference is silently dropped
    from ``-m functional``/``-m reliability`` selections.

    Level labels (unit/component/integration/system) never determine scope:
    only the executable owner of a test does.  Real full-chain evidence is
    restricted to tests/e2e; offline proofs belong to module/contracts.
    """
    for item in items:
        try:
            parts = item.path.relative_to(_TESTS_ROOT).parts
        except ValueError:
            continue
        if not parts:
            continue
        scope = (
            "e2e"
            if parts[0] == "e2e"
            else ("cross_module" if parts[0] == "cross_module" else "module")
        )
        existing = {marker.name for marker in item.iter_markers()}
        if "requires_int_manifest" in existing:
            raise pytest.UsageError(f"{item.nodeid}: requires_int_manifest is fixture-derived")
        if scope == "cross_module" and "int_manifest" in getattr(item, "fixturenames", ()):
            item.add_marker(pytest.mark.requires_int_manifest)
        declared_scope = existing & _SCOPE_MARKERS
        if declared_scope and (
            len(declared_scope) != 1
            or (scope in {"cross_module", "e2e"} and declared_scope != {scope})
            or (scope == "module" and declared_scope not in ({"unit"}, {"module"}))
        ):
            raise pytest.UsageError(
                f"{item.nodeid}: invalid scope markers {sorted(declared_scope)}, "
                f"owner scope {scope}"
            )
        if not declared_scope:
            item.add_marker(getattr(pytest.mark, scope))

        goal = existing & _OBJECTIVE_MARKERS
        if not goal:
            inferred = (
                "performance"
                if "performance" in parts
                else "reliability"
                if "reliability" in parts
                else "functional"
            )
            item.add_marker(getattr(pytest.mark, inferred))
        elif len(goal) != 1:
            raise pytest.UsageError(f"{item.nodeid}: multiple objective markers {sorted(goal)}")
        tokens = set(item.path.stem.split("_")) | set(parts)
        for protocol in _PROTOCOL_MARKERS:
            if protocol in tokens and protocol not in existing:
                item.add_marker(getattr(pytest.mark, protocol))
        if "mock" in tokens and "mock_service" not in existing:
            item.add_marker(pytest.mark.mock_service)
        if scope == "e2e" and "mock_service" in {marker.name for marker in item.iter_markers()}:
            raise pytest.UsageError(f"{item.nodeid}: full-chain E2E cannot use mocked dependencies")


@pytest.fixture
async def modbus_server() -> AsyncGenerator[ModbusMockServer, None]:
    server = ModbusMockServer()
    await server.start()
    try:
        yield server
    finally:
        await server.stop()


@pytest.fixture
async def iec104_server() -> AsyncGenerator[IEC104MockServer, None]:
    server = IEC104MockServer()
    await server.start()
    try:
        yield server
    finally:
        await server.stop()


# ---------------------------------------------------------------------------
# 真实外部服务（Redis）——session 级，环境变量优先，否则本机
# Docker Compose；两者都不可用时明确 skip，绝不退化为 mock。
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def _compose_stack() -> Iterator[str]:
    """本机 Docker Compose 测试服务栈（按需启动，session 结束销毁）。"""
    from tests.fixtures.services import compose

    if not compose.docker_available():
        pytest.skip(
            "SKIPPED: real service environment not configured "
            "(env vars unset and docker unavailable)"
        )
    port = compose.compose_up()
    try:
        yield f"127.0.0.1:{port}"
    finally:
        compose.compose_down()


@pytest.fixture(scope="session")
def redis_service(request: pytest.FixtureRequest) -> str:
    """真实 Redis 地址（如 ``127.0.0.1:6379``）。

    ``WIND_HUB_TEST_REDIS`` 指向外部实例时直接使用且不管理其生命周期。
    """
    from tests.fixtures.services import compose
    from tests.support.env import redis_address_from_env

    external = redis_address_from_env()
    if external is not None:
        return external
    address = request.getfixturevalue("_compose_stack")
    compose.wait_services_healthy(["redis"])
    return str(address)


@pytest.fixture(scope="session")
def nats_service() -> Iterator[str]:
    """Provide a real NATS endpoint, owning only the test container we create."""
    import asyncio
    import os
    import secrets
    import subprocess
    import time

    from tests.fixtures.services import compose

    external = os.environ.get("WIND_HUB_TEST_NATS")
    if external:
        yield external
        return
    if not compose.docker_available():
        pytest.skip("BLOCKED: real NATS requires Docker or WIND_HUB_TEST_NATS")
    container_name = f"wind-hub-test-nats-{secrets.token_hex(6)}"
    command = [
        "docker",
        "run",
        "--detach",
        "--rm",
        "--pull=never",
        "--publish",
        "127.0.0.1::4222",
        "--name",
        container_name,
        "nats:2.10",
        "-js",
    ]
    launched = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    if launched.returncode != 0:
        pytest.skip(f"BLOCKED: cannot provision real NATS: {launched.stderr.strip()}")
    container_id = launched.stdout.strip()
    try:
        published = subprocess.run(
            ["docker", "port", container_id, "4222/tcp"],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        port = int(published.stdout.strip().splitlines()[0].rsplit(":", 1)[-1])
        endpoint = f"nats://127.0.0.1:{port}"

        import nats

        async def ready() -> None:
            async with asyncio.timeout(3):
                client = await nats.connect(endpoint, allow_reconnect=False, connect_timeout=1)
                try:
                    await client.jetstream(timeout=1).account_info()
                finally:
                    await client.close()

        start = time.monotonic()
        while time.monotonic() - start < 15:
            try:
                asyncio.run(ready())
                break
            except (OSError, nats.errors.Error) as exc:
                print(endpoint, round(time.monotonic() - start, 2), repr(exc))
                time.sleep(0.2)
        else:
            state = subprocess.run(
                ["docker", "inspect", "--format", "{{.State.Status}}", container_id],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            pytest.skip(f"BLOCKED: managed JetStream not ready: {endpoint} {state.stdout.strip()}")
        yield endpoint
    finally:
        subprocess.run(
            ["docker", "rm", "-f", container_id],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
