"""B8 系统级复核：CLI 部署预检与 TOCTOU（任务 §4）。

真实 Compose 解析 + 真实 Configuration gRPC：全量 Service ID 唯一性（含
未选中服务）、预检期间输入漂移拒绝、Configuration Hash 变化拒绝、本地
flock 串行化、up/start 均过预检、--no-recreate 保留运行容器（真实 Docker）。
本地锁与文件指纹仅为本机安全措施，不冒充跨主机 Owner Fencing。
"""

from __future__ import annotations

import fcntl
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest
import yaml

from cli.deployment_config import _deployment_settings
from deployment import service as deployment_service
from tests.fixtures.services.compose import docker_available

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.safety,
]


def _compose(
    tmp_path: Path, services: dict[str, str], endpoint: str = "127.0.0.1:1"
) -> tuple[Path, Path]:
    """services: 服务名 -> SERVICE_ID；返回 (compose, cli.yaml)。"""
    compose = tmp_path / "compose.yaml"
    compose.write_text(
        yaml.safe_dump(
            {
                "services": {
                    name: {
                        "image": "redis:7-alpine",
                        "environment": {"SERVICE_ID": sid, "CONFIGURATION_ENDPOINT": endpoint},
                    }
                    for name, sid in services.items()
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text(
        "WINDHUB_IMAGE=example@sha256:" + "a" * 64 + "\n", encoding="utf-8"
    )
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0.0",
                "file_version": "1.0.0",
                "configuration": {"endpoint": endpoint},
                "docker": {"compose_file": str(compose), "project": "windhub-business"},
            }
        ),
        encoding="utf-8",
    )
    return compose, bootstrap


@pytest.fixture
def config_endpoint(tmp_path: Path):
    """真实 Configuration gRPC（生产 ConfigurationRpcService）。"""
    from tests.storage_service.lifecycle.test_offline_recovery_chain_real import (
        _ConfigService,
        _migrated_seed,
    )

    database = tmp_path / "configuration.sqlite3"
    _migrated_seed(database)
    # 独立身份避免与本机既有停机实例冲突，保留真实 Docker 归属检查。
    service_id = f"collector-{uuid4().hex}"
    with closing(sqlite3.connect(database)) as db, db:
        for table, column in (
            ("serv_collector", "id"),
            ("task_collector", "collector_id"),
            ("task_delivery", "collector_id"),
        ):
            db.execute(
                f"UPDATE {table} SET {column}=? WHERE {column}='collector-realtime'",
                (service_id,),
            )
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
    service = _ConfigService(database)
    try:
        yield f"127.0.0.1:{service.port}", service_id
    finally:
        service.stop()


def test_compose_duplicate_service_ids_rejected_even_for_partial_selection(
    tmp_path: Path,
) -> None:
    """全量解析出的 Compose 存在重复 Service ID 时，部分选择也拒绝（§4）。"""
    _compose(
        tmp_path,
        {
            "collector-realtime": "dup-id",
            "collector-reliable": "dup-id",
            "sink": "sink-main",
        },
    )
    bootstrap = tmp_path / "cli.yaml"
    with pytest.raises(deployment_service.DeploymentError, match="duplicate Service IDs"):
        deployment_service._configuration_ready(
            _deployment_settings(bootstrap), ["collector-realtime"]
        )


def test_missing_service_id_in_resolved_compose_is_rejected(tmp_path: Path) -> None:
    """业务服务缺失 SERVICE_ID 一律拒绝（§4 身份）。"""
    endpoint = "127.0.0.1:1"
    compose = tmp_path / "compose.yaml"
    compose.write_text(
        yaml.safe_dump({"services": {"collector-realtime": {"image": "redis:7-alpine"}}}),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text(
        "WINDHUB_IMAGE=example@sha256:" + "a" * 64 + "\n", encoding="utf-8"
    )
    bootstrap = tmp_path / "cli.yaml"
    bootstrap.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0.0",
                "file_version": "1.0.0",
                "configuration": {"endpoint": endpoint},
                "docker": {"compose_file": str(compose), "project": "windhub-business"},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(
        deployment_service.DeploymentError
    ):  # fail-closed（消息含 KeyError 面，见 P3）
        deployment_service._configuration_ready(
            _deployment_settings(bootstrap), ["collector-realtime"]
        )


def test_guards_reject_input_drift_during_preflight(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """预检期间 compose/.env/bootstrap 被修改必须拒绝 up（§4 TOCTOU）。"""
    compose, bootstrap = _compose(tmp_path, {"collector-realtime": "collector-realtime"})

    def drift_then_ready(config: Path | None, selected: list[str]) -> str:
        compose.write_text(compose.read_text() + "\n# drifted\n", encoding="utf-8")
        return "0" * 64

    monkeypatch.setattr(deployment_service, "_execute_compose", lambda command: None)
    monkeypatch.setattr(deployment_service, "_configuration_ready", drift_then_ready)
    with pytest.raises(Exception, match="inputs changed during preflight"):
        deployment_service._guarded_business_up(
            [
                "docker",
                "compose",
                "-f",
                str(compose),
                "--env-file",
                str(tmp_path / ".env"),
                "-p",
                "windhub-business",
            ],
            ["collector-realtime"],
            _deployment_settings(bootstrap),
        )


def test_configuration_hash_recheck_rejects_midflight_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config_endpoint: tuple[str, str]
) -> None:
    """DTO 读取期间全局 Hash 变化必须拒绝部署（§4 Hash TOCTOU）。"""
    assert docker_available(), "BLOCKED: 部署预检需要查询真实 Docker daemon"
    compose, bootstrap = _compose(
        tmp_path, {"collector-realtime": config_endpoint[1]}, config_endpoint[0]
    )
    import grpc

    from contracts import configuration_pb2_grpc as config_rpc

    calls = {"n": 0}

    class _DriftingHash:
        def __init__(self, real: object) -> None:
            self._real = real

        def __getattr__(self, name: str) -> object:
            return getattr(self._real, name)

        def GetDatabaseInfo(  # noqa: N802 - gRPC stub 方法名
            self, request: object, timeout: float | None = None
        ) -> object:
            calls["n"] += 1
            info = self._real.GetDatabaseInfo(request, timeout=timeout)
            if calls["n"] >= 2:
                # 真实 DTO 校验后制造全局 Hash 漂移。
                info = type(info)(
                    ready=info.ready,
                    config_hash="0" * 64 if info.config_hash != "0" * 64 else "1" * 64,
                )
            return info

    real_channel = grpc.insecure_channel

    def hooked_channel(endpoint: str, *args: object, **kwargs: object) -> object:
        channel = real_channel(endpoint, *args, **kwargs)
        stub = config_rpc.ConfigurationServiceStub(channel)
        channel_stub = _DriftingHash(stub)
        monkeypatch.setattr(config_rpc, "ConfigurationServiceStub", lambda _c: channel_stub)
        return channel

    monkeypatch.setattr(deployment_service.grpc, "insecure_channel", hooked_channel)
    monkeypatch.setattr(deployment_service, "_execute_compose", lambda command: None)
    with pytest.raises(Exception, match="changed during deployment preflight|Hash recheck"):
        deployment_service._guarded_business_up(
            [
                "docker",
                "compose",
                "-f",
                str(compose),
                "--env-file",
                str(tmp_path / ".env"),
                "-p",
                "windhub-business",
            ],
            ["collector-realtime"],
            _deployment_settings(bootstrap),
        )


def test_local_flock_serializes_concurrent_deploys(tmp_path: Path) -> None:
    """本地 flock 独占：并发部署串行（§4 本地锁≠跨主机围栏）。"""
    compose, _bootstrap = _compose(tmp_path, {"sink": "sink-main"})
    holder = subprocess.Popen(
        [
            "python3",
            "-c",
            (
                "import fcntl,time,sys\n"
                f"f=open({str(compose)!r}, 'rb')\n"
                "fcntl.flock(f.fileno(), fcntl.LOCK_EX)\n"
                "print('held', flush=True)\n"
                "time.sleep(8)\n"
            ),
        ],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert holder.stdout is not None
        assert holder.stdout.readline().strip() == "held"
        with compose.open("rb") as probe, pytest.raises(BlockingIOError):
            fcntl.flock(probe.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        holder.kill()
        holder.wait(timeout=10)


@pytest.mark.parametrize("action", ["up", "start"])
def test_up_and_start_both_pass_through_preflight(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config_endpoint: tuple[str, str], action: str
) -> None:
    """deploy up 与 service compose up/start 均经正式预检（§4）。"""
    compose, bootstrap = _compose(
        tmp_path, {"collector-realtime": config_endpoint[1]}, config_endpoint[0]
    )
    recorded: list[str] = []
    import grpc as grpc_lib

    from contracts import common_pb2
    from contracts import configuration_pb2_grpc as config_rpc

    with grpc_lib.insecure_channel(config_endpoint[0]) as channel:
        real_hash = (
            config_rpc.ConfigurationServiceStub(channel)
            .GetDatabaseInfo(common_pb2.Empty(), timeout=10)
            .config_hash
        )

    def fake_ready(config: Path | None, selected: list[str]) -> str:
        recorded.append("preflight")
        return real_hash

    monkeypatch.setattr(deployment_service, "_configuration_ready", fake_ready)

    def capture(command: list[str]) -> None:
        verb = next((item for item in command if item in ("up", "start", "--quiet")), command[-1])
        recorded.append(verb)

    monkeypatch.setattr(deployment_service, "_execute_compose", capture)
    deployment_service._guarded_business_up(
        [
            "docker",
            "compose",
            "-f",
            str(compose),
            "--env-file",
            str(tmp_path / ".env"),
            "-p",
            "windhub-business",
        ],
        ["collector-realtime"],
        _deployment_settings(bootstrap),
        action=action,
    )
    assert recorded[0] == "--quiet", f"compose config 校验先于预检: {recorded}"
    assert recorded[1] == "preflight", f"{action} 必须先预检: {recorded}"
    assert recorded[2] == action, f"最终动作须为 {action}: {recorded}"


def test_no_recreate_preserves_running_container_identity(tmp_path: Path) -> None:
    """同一隔离 Compose 项目内实测运行、已退出、缺失三种状态及重复部署。"""
    assert docker_available(), "BLOCKED: 容器身份核验要求 Docker daemon"
    project = f"windhub-b8nr-{uuid4().hex}"
    compose = tmp_path / "compose.yaml"
    env = tmp_path / ".env"
    env.write_text("", encoding="utf-8")
    command = ["docker", "compose", "-f", str(compose), "--env-file", str(env), "-p", project]

    def configure(version: str) -> None:
        services = {
            name: {
                "image": "redis:7-alpine",
                "environment": {"VERSION": version},
                "healthcheck": {
                    "test": ["CMD", "redis-cli", "ping"],
                    "interval": "1s",
                    "timeout": "2s",
                    "retries": 30,
                },
            }
            for name in ("running", "stopped", "absent")
        }
        compose.write_text(yaml.safe_dump({"services": services}), encoding="utf-8")

    def run(*args: str) -> str:
        return subprocess.run(
            [*command, *args], capture_output=True, text=True, check=True, timeout=180
        ).stdout.strip()

    def identity(name: str) -> str:
        container = run("ps", "--all", "--quiet", name)
        assert container and len(container.splitlines()) == 1
        return container

    def verify_running(name: str, expected: str) -> None:
        assert run("exec", "-T", name, "printenv", "VERSION") == expected
        assert run("exec", "-T", name, "redis-cli", "ping") == "PONG"

    configure("1")
    try:
        run("up", "-d", "--wait", "running", "stopped")
        run("stop", "stopped")
        original = {name: identity(name) for name in ("running", "stopped")}
        exited = run("ps", "--all", "--status", "exited", "--quiet", "stopped")
        assert exited == original["stopped"]
        assert not run("ps", "--all", "--quiet", "absent")
        configure("2")
        for _ in range(2):
            run(
                "up",
                "-d",
                "--wait",
                "--no-deps",
                "--no-recreate",
                "running",
                "stopped",
                "absent",
            )
            for name, container in original.items():
                assert identity(name) == container
            verify_running("running", "1")
            verify_running("stopped", "1")
            verify_running("absent", "2")
            original["absent"] = identity("absent")
    finally:
        run("down", "-v", "--remove-orphans")
