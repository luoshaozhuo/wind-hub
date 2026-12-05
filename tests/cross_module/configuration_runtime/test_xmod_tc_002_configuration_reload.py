"""XMOD-TC-002-01: Configuration -> business service explicit reload.

Real Configuration gRPC service over a private Seed copy, the real
``get_runtime_config`` fetch, the real ``collector_plan`` business conversion
and the real ``RuntimeReloadManager`` lifecycle. The business side must apply a
Configuration mutation only through an explicit reload.
"""

from __future__ import annotations

import shutil
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from collector.infrastructure.runtime_config import collector_plan
from configuration_service.server import ConfigurationRpcService
from contracts import common_pb2 as common
from contracts import configuration_pb2 as config
from contracts import configuration_pb2_grpc as config_rpc
from core.application.runtime_config_model import ConfigSource
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.runtime_config import RuntimeBootstrap, get_runtime_config

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]

ROOT = Path(__file__).resolve().parents[3]
SEED = ROOT / "deploy" / "windhub_configuration.sqlite3"
ADMIN_TOKEN = "xmod-reload-admin-token"
SERVICE = "collector-realtime"


def _field(column: str, value: Any) -> config.ScalarField:
    scalar = common.ScalarValue()
    if isinstance(value, bool):
        scalar.bool_value = value
    elif isinstance(value, int):
        scalar.uint64_value = value
    elif isinstance(value, str):
        scalar.string_value = value
    else:
        raise TypeError(value)
    return config.ScalarField(column=column, value=scalar)


@pytest.fixture
def configuration_endpoint(tmp_path: Path) -> Any:
    database = tmp_path / "configuration.sqlite3"
    shutil.copyfile(SEED, database)
    executor = ThreadPoolExecutor(max_workers=4)
    server = grpc.server(executor)
    config_rpc.add_ConfigurationServiceServicer_to_server(
        ConfigurationRpcService(database, ADMIN_TOKEN), server
    )
    port = server.add_insecure_port("127.0.0.1:0")
    assert port > 0
    server.start()
    try:
        yield f"127.0.0.1:{port}"
    finally:
        server.stop(grace=0).wait(timeout=10)


def _bootstrap(endpoint: str) -> RuntimeBootstrap:
    return RuntimeBootstrap(service_id=SERVICE, configuration_endpoint=endpoint)


async def _prepare(source: ConfigSource[Any]) -> Any:
    return collector_plan(source.config)


async def test_configuration_mutation_activates_only_after_explicit_reload(
    configuration_endpoint: str,
) -> None:
    applied: list[Any] = []
    closed: list[Any] = []

    async def activate(plan: Any) -> None:
        applied.append(plan)

    async def discard(plan: Any) -> None:
        raise AssertionError(f"prepared plan must never be discarded here: {plan}")

    async def close_old(plan: Any) -> None:
        closed.append(plan)

    async def fetch() -> ConfigSource[Any]:
        return await get_runtime_config(
            _bootstrap(configuration_endpoint), config.SERVICE_COLLECTOR
        )

    initial = await fetch()
    initial_plan = await _prepare(initial)
    manager: RuntimeReloadManager[Any] = RuntimeReloadManager(
        EffectiveConfiguration(initial, initial_plan, loaded_at=datetime.now(UTC)),
        fetch=fetch,
        prepare=_prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )
    task_id = initial_plan.devices[0].task_id
    assert initial_plan.devices[0].desired_state == "START"

    channel = grpc.insecure_channel(configuration_endpoint)
    stub = config_rpc.ConfigurationServiceStub(channel)
    admin = (("authorization", f"Bearer {ADMIN_TOKEN}"),)
    try:
        info = stub.GetDatabaseInfo(common.Empty(), metadata=admin, timeout=10)
        disabled = stub.UpdateResources(
            config.UpdateResourcesRequest(
                request_id=f"xmod-{uuid4().hex}",
                expected_revision=info.config_revision,
                mutations=[
                    config.ResourceMutation(
                        action=config.MUTATION_SET_ENABLED,
                        key=config.ResourceKey(
                            type=config.RESOURCE_TASK_COLLECTOR,
                            key_fields=[_field("id", task_id)],
                        ),
                        record=config.ResourceRecord(
                            type=config.RESOURCE_TASK_COLLECTOR,
                            fields=[_field("enabled", False)],
                        ),
                    )
                ],
            ),
            metadata=admin,
            timeout=10,
        )
        assert disabled.revision == info.config_revision + 1

        # The mutation is persisted, but the running business resource must
        # stay untouched until an explicit reload.
        assert manager.current.source.revision == initial.revision
        assert manager.current.resource.devices[0].desired_state == "START"
        assert applied == [] and closed == []

        outcome = await manager.reload()
        assert outcome.result == "APPLIED"
        assert outcome.revision == disabled.revision
        assert manager.current.resource.devices[0].desired_state == "STOP"
        assert manager.current.source.revision == disabled.revision
        assert len(applied) == 1 and applied[0].devices[0].desired_state == "STOP"
        assert closed == [initial_plan]

        unchanged = await manager.reload()
        assert unchanged.result == "UNCHANGED"
        assert unchanged.revision == disabled.revision
        assert len(applied) == 1

        restored = stub.UpdateResources(
            config.UpdateResourcesRequest(
                request_id=f"xmod-{uuid4().hex}",
                expected_revision=disabled.revision,
                mutations=[
                    config.ResourceMutation(
                        action=config.MUTATION_SET_ENABLED,
                        key=config.ResourceKey(
                            type=config.RESOURCE_TASK_COLLECTOR,
                            key_fields=[_field("id", task_id)],
                        ),
                        record=config.ResourceRecord(
                            type=config.RESOURCE_TASK_COLLECTOR,
                            fields=[_field("enabled", True)],
                        ),
                    )
                ],
            ),
            metadata=admin,
            timeout=10,
        )
        round_trip = await manager.reload()
        assert round_trip.result == "APPLIED"
        assert round_trip.revision == restored.revision
        assert manager.current.resource.devices[0].desired_state == "START"
    finally:
        channel.close()


async def test_restart_required_error_maps_to_restart_outcome(
    configuration_endpoint: str,
) -> None:
    async def fetch() -> ConfigSource[Any]:
        return await get_runtime_config(
            _bootstrap(configuration_endpoint), config.SERVICE_COLLECTOR
        )

    async def raise_restart(plan: Any) -> Any:
        raise RestartRequiredError("membership changed")

    async def nothing(plan: Any) -> None:
        return None

    initial = await fetch()
    manager: RuntimeReloadManager[Any] = RuntimeReloadManager(
        EffectiveConfiguration(initial, "live", loaded_at=datetime.now(UTC)),
        fetch=fetch,
        prepare=raise_restart,
        activate=nothing,
        discard=nothing,
        close_old=nothing,
    )
    channel = grpc.insecure_channel(configuration_endpoint)
    stub = config_rpc.ConfigurationServiceStub(channel)
    admin = (("authorization", f"Bearer {ADMIN_TOKEN}"),)
    try:
        info = stub.GetDatabaseInfo(common.Empty(), metadata=admin, timeout=10)
        stub.UpdateResources(
            config.UpdateResourcesRequest(
                request_id=f"xmod-{uuid4().hex}",
                expected_revision=info.config_revision,
                mutations=[
                    config.ResourceMutation(
                        action=config.MUTATION_SET_ENABLED,
                        key=config.ResourceKey(
                            type=config.RESOURCE_TASK_COLLECTOR,
                            key_fields=[_field("id", "collector-sim:simulation_all")],
                        ),
                        record=config.ResourceRecord(
                            type=config.RESOURCE_TASK_COLLECTOR,
                            fields=[_field("enabled", False)],
                        ),
                    )
                ],
            ),
            metadata=admin,
            timeout=10,
        )
        outcome = await manager.reload()
        assert outcome.result == "RESTART_REQUIRED"
        assert manager.current.resource == "live"
    finally:
        channel.close()
