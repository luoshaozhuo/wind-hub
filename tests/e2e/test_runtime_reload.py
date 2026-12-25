"""Cross-module explicit reload: real Configuration -> real business CommonService.

A real Configuration gRPC service over a Schema 2.4.0 seed copy, the real
``get_runtime_config`` fetch, the real ``collector_plan`` conversion, the real
``RuntimeReloadManager`` lifecycle and the real ``CollectorCommonService``
gRPC surface. The reload contract is judged from the business service's
effective state (GetConfig/GetServiceStatus/plan), never from the RPC reply
alone. Protocol drivers are lightweight stubs: no cross-service call is
replaced by a mock.
"""

from __future__ import annotations

import asyncio
import subprocess
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from collector.infrastructure.adapters.inbound.grpc.service import CollectorCommonService
from collector.infrastructure.runtime_config import collector_plan
from collector.main import CollectorCandidate, _static_signature
from configuration_service.infrastructure.adapters.inbound.server import (
    ConfigurationCommonService,
    ConfigurationRpcService,
)
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config
from contracts import configuration_pb2_grpc as config_rpc
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reload,
    pytest.mark.real_service,
]

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "deploy" / "windhub_configuration.sqlite3"
REHEARSE = ROOT / "scripts" / "rehearse_configuration_schema.py"
ADMIN_TOKEN = "e2e-reload-admin-token-0123456789abcdef"
SERVICE = "collector-reliable"


class _StubWorker:
    desired_state = "STOP"
    actual_state = "STOPPED"


class _StubAcquisition:
    """Protocol-driver stand-in; the Configuration boundary stays real."""

    def __init__(self) -> None:
        self.workers: dict[str, _StubWorker] = {}
        self.errors: dict[str, int] = {}
        self.switches: list[str] = []

    async def switch_task_state(self, plan: Any, revision: str | None = None) -> None:
        self.switches.append(revision or "")


class _StubPublisher:
    connected = True


class _StubTelemetry:
    pass


def _migrated_seed(tmp_path: Path) -> Path:
    seed = tmp_path / "seed_2_1_0.sqlite3"
    result = subprocess.run(
        [sys.executable, str(REHEARSE), "--source", str(SEED), "--output", str(seed)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    from scripts.deployment.compile_tasks import compile_copy

    ordered = tmp_path / "seed-2.4.sqlite3"
    compile_copy(seed, ordered)
    return ordered


@asynccontextmanager
async def _stack(tmp_path: Path) -> AsyncIterator[dict[str, Any]]:
    """Real Configuration gRPC plus a real Collector Common service."""
    seed = _migrated_seed(tmp_path)
    config_server = grpc.aio.server()
    owner = ConfigurationRpcService(seed, ADMIN_TOKEN)
    config_rpc.add_ConfigurationServiceServicer_to_server(owner, config_server)
    bootstrap_config = config.ConfigurationBootstrapConfig(
        service_id="configuration",
        hostname="configuration",
        bind_host="127.0.0.1",
        port=0,
        max_request_bytes=4 * 1024 * 1024,
        max_concurrent_queries=8,
        page_size=100,
        max_workers=2,
    )
    common_rpc.add_CommonServiceServicer_to_server(
        ConfigurationCommonService(
            service_id="configuration",
            database=seed,
            lock=owner._lock,
            admin_token=ADMIN_TOKEN,
            bootstrap_loader=lambda: (bootstrap_config, ("immutable",)),
            on_page_limit=owner.set_page_limit,
        ),
        config_server,
    )
    config_port = config_server.add_insecure_port("127.0.0.1:0")
    await config_server.start()

    bootstrap = RuntimeBootstrap(
        service_id=SERVICE,
        configuration_endpoint=f"127.0.0.1:{config_port}",
    )
    initial = await get_runtime_config(bootstrap, config.SERVICE_COLLECTOR)
    plan = collector_plan(initial.config)
    acquisition = _StubAcquisition()
    publisher = _StubPublisher()
    telemetry = _StubTelemetry()
    static_signature = _static_signature(initial)

    async def fetch() -> CurrentRuntimeConfig:
        return await get_runtime_config(bootstrap, config.SERVICE_COLLECTOR)

    async def prepare(source: CurrentRuntimeConfig) -> CollectorCandidate:
        candidate = CollectorCandidate(source=source, plan=collector_plan(source.config))
        if _static_signature(source) != static_signature:
            raise RestartRequiredError(
                "Collector connection, listener or runtime parameters changed"
            )
        return candidate

    async def activate(candidate: CollectorCandidate) -> None:
        await acquisition.switch_task_state(candidate.plan, revision=candidate.source.config_hash)

    async def discard(_candidate: CollectorCandidate) -> None:
        return None

    async def close_old(_previous: CollectorCandidate) -> None:
        return None

    manager: RuntimeReloadManager[CollectorCandidate] = RuntimeReloadManager(
        EffectiveConfiguration(
            source=initial,
            resource=CollectorCandidate(source=initial, plan=plan),
            loaded_at=datetime.now(UTC),
        ),
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )
    business_server = grpc.aio.server()
    common_rpc.add_CommonServiceServicer_to_server(
        CollectorCommonService(SERVICE, manager, acquisition, publisher, telemetry),
        business_server,
    )
    business_port = business_server.add_insecure_port("127.0.0.1:0")
    await business_server.start()
    try:
        yield {
            "config_server": config_server,
            "config_port": config_port,
            "business_port": business_port,
            "manager": manager,
            "acquisition": acquisition,
        }
    finally:
        await business_server.stop(grace=0)
        await config_server.stop(grace=0)


def _admin() -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {ADMIN_TOKEN}"),)


async def _applied(stub: common_rpc.CommonServiceStub) -> tuple[str, Any]:
    response = await stub.GetConfig(common.Empty(), timeout=10)
    payload = config.CollectorRuntimeConfig()
    assert response.applied_config.Unpack(payload)
    return response.config_hash, payload


def _task_key(name: str) -> config.ResourceKey:
    return config.ResourceKey(
        type=config.RESOURCE_TASK_COLLECTOR,
        key_fields=[config.ScalarField(column="id", value=common.ScalarValue(string_value=name))],
    )


def _collector_key() -> config.ResourceKey:
    return config.ResourceKey(
        type=config.RESOURCE_SERV_COLLECTOR,
        key_fields=[
            config.ScalarField(column="id", value=common.ScalarValue(string_value=SERVICE))
        ],
    )


@pytest.mark.asyncio
async def test_cross_module_reload_lifecycle_covers_all_four_states(tmp_path: Path) -> None:
    async with _stack(tmp_path) as stack:
        config_channel = grpc.aio.insecure_channel(f"127.0.0.1:{stack['config_port']}")
        business_channel = grpc.aio.insecure_channel(f"127.0.0.1:{stack['business_port']}")
        configuration = config_rpc.ConfigurationServiceStub(config_channel)
        business = common_rpc.CommonServiceStub(business_channel)

        applied_hash, applied = await _applied(business)
        assert applied.service.service_id == SERVICE
        task_id = applied.tasks[0].id
        assert applied.tasks[0].effective_enabled is True
        info = await configuration.GetDatabaseInfo(common.Empty(), metadata=_admin(), timeout=10)
        assert info.config_hash == applied_hash  # 生效 Hash 与权威 Hash 一致

        # UNCHANGED: no configuration change must not rebuild resources.
        unchanged = await business.ReloadConfig(
            common.ReloadConfigRequest(request_id=f"e2e-{uuid4().hex}"), timeout=10
        )
        assert unchanged.result == common.RELOAD_UNCHANGED
        assert unchanged.config_hash == applied_hash
        assert stack["acquisition"].switches == []

        # APPLIED: real mutation activates only after an explicit reload.
        await configuration.UpdateResources(
            config.UpdateResourcesRequest(
                request_id=f"e2e-{uuid4().hex}",
                mutations=[
                    config.ResourceMutation(
                        action=config.MUTATION_SET_ENABLED,
                        key=_task_key(task_id),
                        record=config.ResourceRecord(
                            type=config.RESOURCE_TASK_COLLECTOR,
                            fields=[
                                config.ScalarField(
                                    column="enabled",
                                    value=common.ScalarValue(bool_value=False),
                                )
                            ],
                        ),
                    )
                ],
            ),
            metadata=_admin(),
            timeout=10,
        )
        served_hash, served = await _applied(business)
        assert served_hash == applied_hash  # 未显式 Reload 前生效配置不得漂移
        assert served.tasks[0].effective_enabled is True

        applied_outcome = await business.ReloadConfig(
            common.ReloadConfigRequest(request_id=f"e2e-{uuid4().hex}"), timeout=10
        )
        assert applied_outcome.result == common.RELOAD_APPLIED
        assert applied_outcome.config_hash != applied_hash
        new_hash, new_state = await _applied(business)
        assert new_hash == applied_outcome.config_hash
        assert new_state.tasks[0].effective_enabled is False  # 实际生效状态
        assert stack["acquisition"].switches == [new_hash]

        # Concurrent explicit reloads serialize through the manager lock.
        pair = await asyncio.gather(
            business.ReloadConfig(common.ReloadConfigRequest(request_id=f"e2e-{uuid4().hex}")),
            business.ReloadConfig(common.ReloadConfigRequest(request_id=f"e2e-{uuid4().hex}")),
        )
        assert [item.result for item in pair].count(common.RELOAD_UNCHANGED) == 2
        assert stack["acquisition"].switches == [new_hash]

        # RESTART_REQUIRED: static listener/identity change keeps the old config.
        await configuration.UpdateResources(
            config.UpdateResourcesRequest(
                request_id=f"e2e-{uuid4().hex}",
                mutations=[
                    config.ResourceMutation(
                        action=config.MUTATION_UPDATE,
                        key=_collector_key(),
                        record=config.ResourceRecord(
                            type=config.RESOURCE_SERV_COLLECTOR,
                            fields=[
                                config.ScalarField(
                                    column="port",
                                    value=common.ScalarValue(uint64_value=50099),
                                )
                            ],
                        ),
                    )
                ],
            ),
            metadata=_admin(),
            timeout=10,
        )
        restart = await business.ReloadConfig(
            common.ReloadConfigRequest(request_id=f"e2e-{uuid4().hex}"), timeout=10
        )
        assert restart.result == common.RELOAD_RESTART_REQUIRED
        assert restart.config_hash == new_hash  # 保留旧生效 Hash
        after_hash, after_state = await _applied(business)
        assert after_hash == new_hash
        assert after_state.tasks[0].effective_enabled is False

        # FAILED: dependency loss keeps the previous effective configuration.
        await stack["config_server"].stop(grace=0)
        failed = await business.ReloadConfig(
            common.ReloadConfigRequest(request_id=f"e2e-{uuid4().hex}"), timeout=10
        )
        assert failed.result == common.RELOAD_FAILED
        assert failed.config_hash == new_hash
        failed_hash, failed_state = await _applied(business)
        assert failed_hash == new_hash
        assert failed_state.tasks[0].effective_enabled is False
        await config_channel.close()
        await business_channel.close()


@pytest.mark.asyncio
async def test_watch_first_frame_carries_effective_status(tmp_path: Path) -> None:
    async with _stack(tmp_path) as stack:
        channel = grpc.aio.insecure_channel(f"127.0.0.1:{stack['business_port']}")
        business = common_rpc.CommonServiceStub(channel)
        applied_hash, _ = await _applied(business)
        call = business.Watch(common.WatchRequest(topic="service.status"))
        first = await call.read()
        assert first.topic == "service.status"
        assert first.sequence == 1
        assert first.runtime_instance_id
        assert first.config_hash == applied_hash
        payload = common.GetServiceStatusResponse()
        assert first.data.Unpack(payload)
        assert payload.health in {"READY", "DEGRADED", "DISABLED"}
        call.cancel()
        await channel.close()
