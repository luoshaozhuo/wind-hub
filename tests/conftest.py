"""Shared pytest fixtures and frozen test scope × objective classification.

Each collected test belongs to one scope (unit, module, cross_module or real e2e)
and one goal (functional, performance or reliability).  The owning test
directory determines scope; existing explicit objective markers take priority,
otherwise the objective directory or functional default determines the goal.
Protocol and actual external-dependency markers remain orthogonal.
Full-chain E2E cannot contain mocked participants and must provide real evidence.
"""

from __future__ import annotations

import asyncio
import contextlib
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
async def nats_service() -> str:
    """真实 NATS 地址（默认 ``nats://127.0.0.1:4222``）。

    ``WIND_HUB_TEST_NATS`` 指向外部实例时使用该地址；NATS 不纳入 Redis
    Compose 栈，需由测试环境显式提供（JetStream 在需要 reliable 时另开
    ``-js``）。不可达时明确 skip——绝不退化为内存替身冒充真实链路。
    """
    import os

    from tests.support.wait import WaitTimeoutError, wait_until

    servers = os.environ.get("WIND_HUB_TEST_NATS", "nats://127.0.0.1:4222")
    host_port = servers.removeprefix("nats://").partition("@")[2] or servers.removeprefix("nats://")
    host, _, port = host_port.partition(":")

    async def _reachable() -> bool:
        try:
            _, writer = await asyncio.wait_for(
                asyncio.open_connection(host or "127.0.0.1", int(port or "4222")),
                timeout=1.0,
            )
        except OSError:
            return None
        writer.close()
        with contextlib.suppress(Exception):
            await writer.wait_closed()
        return True

    try:
        reachable = await wait_until(_reachable, timeout=10.0, interval=0.5)
    except WaitTimeoutError:
        reachable = False
    if not reachable:
        pytest.skip(
            f"SKIPPED: real NATS not reachable at {servers} "
            "(set WIND_HUB_TEST_NATS or start a nats server)"
        )
    return servers
