"""Real-gRPC Common RPC conformance matrix across the six business modules.

Each case registers the module's real CommonService on a real gRPC server and
drives the frozen nine-RPC contract over the wire: typed GetConfig, four-state
Reload, Watch frames/cancellation/capacity, and role-scoped authentication
where the module owns an authorization model. Protocol/domain collaborators
are lightweight stubs; no gRPC boundary is mocked.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any, cast
from unittest.mock import AsyncMock, Mock, PropertyMock, call

import grpc
import pytest
from typer.testing import CliRunner

from cli import rpc_commands
from cli.main import app
from collector.application.acquisition import CollectorAcquisition
from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.inbound.grpc.service import CollectorCommonService
from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from commander.application.metrics import CommandMetrics
from commander.application.service_lifecycle import CommanderService, ServiceState
from commander.infrastructure.adapters.inbound.grpc.server import _Authorized
from commander.infrastructure.adapters.inbound.grpc.service import CommanderCommonService
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config
from core.application.runtime_config_model import ConfigSource
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.infrastructure.rpc_auth import (
    ScopedBearerInterceptor,
    load_role_tokens,
    method_scopes,
)
from data_generator.application.runtime import Runtime
from data_generator.infrastructure.adapters.inbound.grpc_auth import GeneratorAuthorization
from data_generator.infrastructure.adapters.inbound.service import GeneratorCommonService
from industrial_gateway.infrastructure.adapters.inbound.grpc.service import GatewayCommonService
from industrial_gateway.infrastructure.observability import GatewayObservability
from industrial_gateway.infrastructure.runtime import GatewayRuntime
from sink_service.infrastructure.runtime import SinkRuntime
from sink_service.infrastructure.service import SinkCommonService
from storage_service.application.config import StorageConfig
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.infrastructure.adapters.inbound.grpc_server import AuthorizationPolicy
from storage_service.infrastructure.adapters.outbound.kafka_consumer import KafkaStorageConsumer
from storage_service.infrastructure.service import StorageCommonService

pytestmark = [pytest.mark.module, pytest.mark.real_service]

READ_TOKEN = "common-read-token-0123456789abcdef0123"
RELOAD_TOKEN = "common-reload-token-0123456789abcdef01"
CONTROL_TOKEN = "common-control-token-0123456789abcd"
SERVICE_IDS = {
    "collector": "collector-svc",
    "commander": "commander-svc",
    "sink": "sink-svc",
    "storage": "storage-svc",
    "gateway": "gateway-svc",
    "data_generator": "dg-svc",
}
BRANCH_TYPES: dict[str, tuple[config.ServiceType.ValueType, str, Any]] = {
    "collector": (config.SERVICE_COLLECTOR, "collector", config.CollectorRuntimeConfig),
    "commander": (config.SERVICE_COMMANDER, "commander", config.CommanderRuntimeConfig),
    "sink": (config.SERVICE_SINK, "sink", config.SinkRuntimeConfig),
    "storage": (config.SERVICE_STORAGE, "storage", config.StorageRuntimeConfig),
    "gateway": (config.SERVICE_GATEWAY, "gateway", config.GatewayRuntimeConfig),
    "data_generator": (
        config.SERVICE_DATA_GENERATOR,
        "data_generator",
        config.DataGeneratorRuntimeConfig,
    ),
}
MODULES = sorted(BRANCH_TYPES)


class _StubWorker:
    desired_state = "STOP"
    actual_state = "STOPPED"


class _StubAcquisition:
    def __init__(self) -> None:
        self.workers: dict[str, _StubWorker] = {}
        self.errors: dict[str, int] = {}


class _StubPublisher:
    redis_health: tuple[tuple[str, bool], ...] = ()
    reliable_rejected = 0
    connected = True


class _StubCommanderHealth:
    state = ServiceState.READY
    ready = True
    journal_operational = True
    dispatcher_operational = True
    persistence_operational = True


class _StubCommanderService:
    def __init__(self) -> None:
        self.metrics = CommandMetrics()

    def events(self) -> list[Any]:
        return []

    def health(self) -> _StubCommanderHealth:
        return _StubCommanderHealth()


class _StubSinkRuntime:
    """Match the SinkRuntime surface the real servicer reads."""

    class _Plan:
        deliveries: list[Any] = []
        config_hash: str = "a" * 64
        service_settings = {"metrics_window_ms": 60000}

    plan = _Plan()
    ready = True

    def actual_state(self, delivery_id: str) -> str:
        return "STOPPED"

    def desired_state(self, delivery_id: str) -> str:
        return "STOP"

    def last_error(self, delivery_id: str) -> str:
        return ""

    async def set_delivery(self, delivery_id: str, *, start: bool) -> str:
        return "STOPPED"

    def metrics(self) -> dict[str, Any]:
        return {}

    async def diagnose(self, target_id: str) -> dict[str, Any]:
        return {}

    def events(self) -> list[Any]:
        return []


class _StubConsumer:
    recovering = False


class _StubGatewayCaller:
    def __init__(self, token_env: str, caller_id: str, permissions: tuple[str, ...]) -> None:
        self.token_env = token_env
        self.caller_id = caller_id
        self.permissions = permissions


class _StubGatewaySecurity:
    def __init__(self, callers: list[_StubGatewayCaller]) -> None:
        self.callers = callers


class _StubGatewayServiceConfig:
    def __init__(self, callers: list[_StubGatewayCaller]) -> None:
        self.security = _StubGatewaySecurity(callers)


class _StubGatewayConfig:
    def __init__(self, callers: list[_StubGatewayCaller]) -> None:
        self.service = _StubGatewayServiceConfig(callers)


class _StubGatewayRuntime:
    def __init__(self, callers: list[_StubGatewayCaller]) -> None:
        self.config = _StubGatewayConfig(callers)
        self.instances: dict[str, Any] = {}
        self.forwarders: dict[str, Any] = {}
        self.observability = GatewayObservability(window_seconds=60, interval_ms=1000)


class _StubDgRuntime:
    counters = {"cycles": 7}
    events: tuple[Any, ...] = ()
    generations: dict[str, Any] = {}


class _FetchControl:
    """Swappable real-manager fetch/prepare behavior for four-state coverage."""

    def __init__(self, module: str, config_hash: str) -> None:
        self.module = module
        self.config_hash = config_hash
        self.mode = "normal"
        self.source = ConfigSource(config_hash=config_hash, config=_envelope(module, config_hash))
        self.activations: list[str] = []

    def rehash(self, config_hash: str) -> None:
        self.config_hash = config_hash
        self.source = ConfigSource(
            config_hash=config_hash, config=_envelope(self.module, config_hash)
        )


def _envelope(module: str, config_hash: str) -> config.ServiceRuntimeConfigResponse:
    service_type, branch, _ = BRANCH_TYPES[module]
    response = config.ServiceRuntimeConfigResponse(
        service_type=service_type,
        service_id=SERVICE_IDS[module],
        config_hash=config_hash,
    )
    dto = getattr(response, branch)
    dto.service.service_id = SERVICE_IDS[module]
    dto.service.enabled = True
    if branch == "storage":
        farm = dto.farms.add()
        farm.farm_id = "farm-a"
        farm.enabled = True
    else:
        dto.farm.farm_id = "farm-a"
        dto.farm.enabled = True
    return response


async def _build_manager(control: _FetchControl) -> RuntimeReloadManager[Any]:
    async def fetch() -> ConfigSource[Any]:
        if control.mode == "fail":
            raise RuntimeError("configuration dependency unavailable")
        return control.source

    async def prepare(source: ConfigSource[Any]) -> Any:
        if control.mode == "restart":
            raise RestartRequiredError("static resource changed")
        return source.config

    async def activate(candidate: Any) -> None:
        control.activations.append(control.config_hash)

    async def discard(_candidate: Any) -> None:
        return None

    async def close_old(_previous: Any) -> None:
        return None

    return RuntimeReloadManager(
        EffectiveConfiguration(
            source=control.source,
            resource=control.source.config,
            loaded_at=datetime.now(UTC),
        ),
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )


class Harness:
    def __init__(
        self,
        module: str,
        server: grpc.aio.Server,
        port: int,
        control: _FetchControl,
        manager: RuntimeReloadManager[Any],
        read_meta: tuple[tuple[str, str], ...] | None,
        reload_meta: tuple[tuple[str, str], ...] | None,
        revoke: Any,
    ) -> None:
        self.module = module
        self.server = server
        self.port = port
        self.control = control
        self.manager = manager
        self.read_meta = read_meta or ()
        self.reload_meta = reload_meta or ()
        self.revoke = revoke

    def channel(self) -> grpc.aio.Channel:
        return grpc.aio.insecure_channel(f"127.0.0.1:{self.port}")

    def stub(self, channel: grpc.aio.Channel) -> common_rpc.CommonServiceAsyncStub:
        return common_rpc.CommonServiceStub(channel)


def _meta(token: str) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {token}"),)


async def _build(
    module: str, monkeypatch: pytest.MonkeyPatch, *, diagnostic_port: Any = None
) -> Harness:
    control = _FetchControl(module, "a" * 64)
    manager = await _build_manager(control)
    read_meta: tuple[tuple[str, str], ...] | None = None
    reload_meta: tuple[tuple[str, str], ...] | None = None

    def _no_revoke() -> None:
        return None

    revoke: Any = _no_revoke
    interceptors: list[grpc.aio.ServerInterceptor] = []

    # 只替换模块内部协作者。实际服务与异步 RPC 通道均使用生成契约。
    servicer: common_rpc.CommonServiceServicer
    if module == "collector":
        servicer = CollectorCommonService(
            SERVICE_IDS[module],
            manager,
            cast(CollectorAcquisition, _StubAcquisition()),
            cast(CollectorPublisher, _StubPublisher()),
            CollectorTelemetry(),
        )
        # Production main.py enforces Bearer scopes through ScopedBearerInterceptor,
        # not inside the servicer. Mount the same interceptor so these cases observe
        # the real authorization boundary instead of an unauthenticated bare service.
        monkeypatch.setenv("WIND_HUB_COLLECTOR_QUERY_TOKEN", READ_TOKEN)
        monkeypatch.setenv("WIND_HUB_COLLECTOR_CONTROL_TOKEN", CONTROL_TOKEN)
        monkeypatch.setenv("WIND_HUB_COLLECTOR_CONFIG_TOKEN", RELOAD_TOKEN)
        interceptors.append(
            ScopedBearerInterceptor(
                load_role_tokens("COLLECTOR", ("query", "control", "config")),
                method_scopes(
                    "windhub.collector.CollectorService",
                    {
                        "ListDevices",
                        "GetDevice",
                        "ListPoints",
                        "GetPoint",
                        "ReadPoints",
                        "ListTasks",
                        "GetTask",
                        "GetPublishingStatus",
                    },
                    {"StartTask", "StopTask", "InterrogateDevice"},
                ),
            )
        )
        read_meta, reload_meta = _meta(READ_TOKEN), _meta(RELOAD_TOKEN)
    elif module == "commander":
        permissions: dict[str, tuple[str, frozenset[str]]] = {
            READ_TOKEN: ("cli-read", frozenset({"query"})),
            RELOAD_TOKEN: ("cli-admin", frozenset({"query", "reload"})),
        }
        servicer = CommanderCommonService(
            _Authorized(
                service=diagnostic_port
                if diagnostic_port is not None
                else cast(CommanderService, _StubCommanderService()),
                permissions=permissions,
            ),
            manager,
            SERVICE_IDS[module],
        )
        read_meta, reload_meta = _meta(READ_TOKEN), _meta(RELOAD_TOKEN)

        def revoke() -> None:
            permissions[READ_TOKEN] = ("cli-read", frozenset())

    elif module == "sink":
        servicer = SinkCommonService(
            diagnostic_port
            if diagnostic_port is not None
            else cast(SinkRuntime, _StubSinkRuntime()),
            manager,
            SERVICE_IDS[module],
        )
        # Sink main.py registers the same production scoped interceptor as Collector.
        monkeypatch.setenv("WIND_HUB_SINK_QUERY_TOKEN", READ_TOKEN)
        monkeypatch.setenv("WIND_HUB_SINK_CONTROL_TOKEN", CONTROL_TOKEN)
        monkeypatch.setenv("WIND_HUB_SINK_CONFIG_TOKEN", RELOAD_TOKEN)
        authorization = ScopedBearerInterceptor(
            load_role_tokens("SINK", ("query", "control", "config")),
            method_scopes(
                "windhub.sink.SinkService",
                {"ListDeliveries", "GetDelivery"},
                {"StartDelivery", "StopDelivery"},
            ),
        )
        interceptors.append(authorization)
        read_meta, reload_meta = _meta(READ_TOKEN), _meta(RELOAD_TOKEN)

        def revoke() -> None:
            authorization.replace_identities({RELOAD_TOKEN: frozenset({"config"})})

    elif module == "storage":
        from tests.storage_service.config_factory import build_storage_config

        values = build_storage_config().model_dump()
        values["auth"] = {
            "callers": [
                {
                    "token_env": "WIND_HUB_STORAGE_READER_TOKEN",
                    "permissions": ["storage.read"],
                    "wind_farms": ["farm-a"],
                },
                {
                    "token_env": "WIND_HUB_STORAGE_OPERATOR_TOKEN",
                    "permissions": ["storage.read", "storage.operate", "storage.admin"],
                    "wind_farms": ["farm-a"],
                },
            ]
        }
        monkeypatch.setenv("WIND_HUB_STORAGE_READER_TOKEN", READ_TOKEN)
        monkeypatch.setenv("WIND_HUB_STORAGE_OPERATOR_TOKEN", RELOAD_TOKEN)
        servicer = StorageCommonService(
            SERVICE_IDS[module],
            manager,
            diagnostic_port
            if diagnostic_port is not None
            else cast(KafkaStorageConsumer, _StubConsumer()),
            StorageRuntimeMetrics(),
            AuthorizationPolicy(StorageConfig.model_validate(values)),
        )
        read_meta, reload_meta = _meta(READ_TOKEN), _meta(RELOAD_TOKEN)

        def revoke() -> None:
            monkeypatch.delenv("WIND_HUB_STORAGE_READER_TOKEN", raising=False)

    elif module == "gateway":
        monkeypatch.setenv("WIND_HUB_GW_READ_TOKEN", READ_TOKEN)
        monkeypatch.setenv("WIND_HUB_GW_ADMIN_TOKEN", RELOAD_TOKEN)
        callers = [
            _StubGatewayCaller("WIND_HUB_GW_READ_TOKEN", "cli-read", ("read",)),
            _StubGatewayCaller(
                "WIND_HUB_GW_ADMIN_TOKEN", "cli-admin", ("read", "lifecycle", "diagnose")
            ),
        ]
        servicer = GatewayCommonService(
            cast(GatewayRuntime, _StubGatewayRuntime(callers)), manager, SERVICE_IDS[module]
        )
        read_meta, reload_meta = _meta(READ_TOKEN), _meta(RELOAD_TOKEN)

        def revoke() -> None:
            monkeypatch.delenv("WIND_HUB_GW_READ_TOKEN", raising=False)

    else:  # data_generator
        identities = {
            READ_TOKEN: ("cli-read", frozenset({"variables_read"})),
            RELOAD_TOKEN: ("cli-admin", frozenset({"variables_read", "generation_manage"})),
        }
        interceptors.append(GeneratorAuthorization(identities))
        servicer = GeneratorCommonService(
            cast(Runtime, _StubDgRuntime()), manager, SERVICE_IDS[module]
        )
        read_meta, reload_meta = _meta(READ_TOKEN), _meta(RELOAD_TOKEN)

        def revoke() -> None:
            identities[READ_TOKEN] = ("cli-read", frozenset())

    server = grpc.aio.server(interceptors=interceptors)
    common_rpc.add_CommonServiceServicer_to_server(servicer, server)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    return Harness(module, server, port, control, manager, read_meta, reload_meta, revoke)


async def _close(harness: Harness) -> None:
    await harness.server.stop(grace=0)


@pytest.mark.parametrize("module", MODULES)
async def test_registration_exposes_all_nine_common_rpcs(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = await _build(module, monkeypatch)
    try:
        channel = harness.channel()
        stub = harness.stub(channel)
        info = await stub.GetServiceInfo(common.Empty(), metadata=harness.read_meta, timeout=5)
        assert info.service_id == SERVICE_IDS[module]
        assert info.runtime_instance_id
        first = await stub.GetServiceInfo(common.Empty(), metadata=harness.read_meta, timeout=5)
        assert first.runtime_instance_id == info.runtime_instance_id  # 同进程稳定
        capabilities = await stub.GetCapabilities(
            common.Empty(), metadata=harness.read_meta, timeout=5
        )
        for name in (
            "GetServiceInfo",
            "GetServiceStatus",
            "GetCapabilities",
            "GetMetrics",
            "GetEvents",
            "Diagnose",
            "GetConfig",
            "ReloadConfig",
            "Watch",
        ):
            assert name in capabilities.rpc_names
        # Common §5.5.2 的业务 Topic 是示例，逐项核实实际声明的能力。
        assert [v for v in capabilities.features if v.startswith("watch:")] == [
            "watch:service.status"
        ]
        await channel.close()
    finally:
        await _close(harness)


@pytest.mark.parametrize("module", MODULES)
async def test_get_config_is_typed_and_agrees_with_status(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = await _build(module, monkeypatch)
    try:
        channel = harness.channel()
        stub = harness.stub(channel)
        response = await stub.GetConfig(common.Empty(), metadata=harness.read_meta, timeout=5)
        _, branch, typed = BRANCH_TYPES[module]
        payload = typed()
        assert response.applied_config.Unpack(payload)
        assert payload.service.service_id == SERVICE_IDS[module]
        assert response.config_hash == "a" * 64
        assert response.HasField("config_loaded_at")
        status = await stub.GetServiceStatus(common.Empty(), metadata=harness.read_meta, timeout=5)
        assert status.config_hash == response.config_hash  # 与 GetServiceStatus 同 Hash
        await channel.close()
    finally:
        await _close(harness)


@pytest.mark.parametrize("module", MODULES)
async def test_reload_four_states_are_reported_accurately(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = await _build(module, monkeypatch)
    try:
        channel = harness.channel()
        stub = harness.stub(channel)

        unchanged = await stub.ReloadConfig(
            common.ReloadConfigRequest(request_id="r-unchanged"),
            metadata=harness.reload_meta,
            timeout=5,
        )
        assert unchanged.result == common.RELOAD_UNCHANGED
        assert unchanged.config_hash == "a" * 64

        harness.control.rehash("b" * 64)
        applied = await stub.ReloadConfig(
            common.ReloadConfigRequest(request_id="r-applied"),
            metadata=harness.reload_meta,
            timeout=5,
        )
        assert applied.result == common.RELOAD_APPLIED
        assert applied.config_hash == "b" * 64

        harness.control.rehash("c" * 64)
        harness.control.mode = "fail"
        failed = await stub.ReloadConfig(
            common.ReloadConfigRequest(request_id="r-failed"),
            metadata=harness.reload_meta,
            timeout=5,
        )
        assert failed.result == common.RELOAD_FAILED
        assert failed.config_hash == "b" * 64  # 失败保留旧生效 Hash
        harness.control.mode = "restart"
        restart = await stub.ReloadConfig(
            common.ReloadConfigRequest(request_id="r-restart"),
            metadata=harness.reload_meta,
            timeout=5,
        )
        assert restart.result == common.RELOAD_RESTART_REQUIRED
        assert restart.config_hash == "b" * 64

        # 同时从正式查询和状态出口核对旧代，防止仅应答携带正确 Hash。
        active = await stub.GetConfig(common.Empty(), metadata=harness.read_meta, timeout=5)
        status = await stub.GetServiceStatus(common.Empty(), metadata=harness.read_meta, timeout=5)
        assert active.config_hash == status.config_hash == applied.config_hash
        typed = BRANCH_TYPES[module][2]()
        assert active.applied_config.Unpack(typed)
        assert typed.service.service_id == SERVICE_IDS[module]

        with pytest.raises(grpc.RpcError) as invalid:
            await stub.ReloadConfig(
                common.ReloadConfigRequest(request_id=""), metadata=harness.reload_meta, timeout=5
            )
        assert invalid.value.code() == grpc.StatusCode.INVALID_ARGUMENT
        await channel.close()
    finally:
        await _close(harness)


@pytest.mark.parametrize("module", MODULES)
async def test_watch_first_frame_change_and_illegal_requests(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = await _build(module, monkeypatch)
    try:
        channel = harness.channel()
        stub = harness.stub(channel)

        with pytest.raises(grpc.RpcError) as unknown_topic:
            call = stub.Watch(
                common.WatchRequest(topic="unknown.topic"), metadata=harness.read_meta
            )
            await call.read()
            call.cancel()
        assert unknown_topic.value.code() == grpc.StatusCode.INVALID_ARGUMENT

        with pytest.raises(grpc.RpcError) as foreign:
            stream = stub.Watch(
                common.WatchRequest(topic="energy_manager.device_control"),
                metadata=harness.read_meta,
                timeout=5,
            )
            await stream.read()
        assert foreign.value.code() == grpc.StatusCode.INVALID_ARGUMENT

        request = common.WatchRequest(topic="service.status")
        request.filter.Pack(common.Empty())
        with pytest.raises(grpc.RpcError) as bad_filter:
            call = stub.Watch(request, metadata=harness.read_meta)
            await call.read()
            call.cancel()
        assert bad_filter.value.code() == grpc.StatusCode.INVALID_ARGUMENT

        call = stub.Watch(common.WatchRequest(topic="service.status"), metadata=harness.read_meta)
        first = await call.read()
        assert isinstance(first, common.WatchFrame)
        assert first.sequence == 1
        assert first.topic == "service.status"
        assert first.config_hash == "a" * 64
        payload = common.GetServiceStatusResponse()
        assert first.data.Unpack(payload)

        harness.control.rehash("b" * 64)
        applied = await stub.ReloadConfig(
            common.ReloadConfigRequest(request_id="watch-change"),
            metadata=harness.reload_meta,
            timeout=5,
        )
        assert applied.result == common.RELOAD_APPLIED  # 生效 Hash 更新后订阅者才可见变化
        changed = await asyncio.wait_for(call.read(), timeout=5)
        assert isinstance(changed, common.WatchFrame)
        assert changed.sequence == 2
        assert changed.config_hash == "b" * 64
        call.cancel()
        await asyncio.sleep(0.3)  # 取消后服务端释放订阅槽
        for _ in range(8):
            probe = stub.Watch(
                common.WatchRequest(topic="service.status"), metadata=harness.read_meta
            )
            frame = await probe.read()
            assert isinstance(frame, common.WatchFrame)
            assert frame.sequence == 1
            probe.cancel()
        await channel.close()
    finally:
        await _close(harness)


async def test_watch_capacity_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = await _build("collector", monkeypatch)
    try:
        channel = harness.channel()
        stub = harness.stub(channel)
        calls = [
            stub.Watch(common.WatchRequest(topic="service.status"), metadata=harness.read_meta)
            for _ in range(8)
        ]
        for watch_call in calls:
            frame = await watch_call.read()
            assert isinstance(frame, common.WatchFrame)
            assert frame.sequence == 1
        overflow = stub.Watch(
            common.WatchRequest(topic="service.status"), metadata=harness.read_meta
        )
        with pytest.raises(grpc.RpcError) as denied:
            await overflow.read()
        assert denied.value.code() == grpc.StatusCode.RESOURCE_EXHAUSTED
        for watch_call in calls:
            watch_call.cancel()
        await channel.close()
    finally:
        await _close(harness)


async def test_concurrent_reload_while_watching(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = await _build("collector", monkeypatch)
    try:
        channel = harness.channel()
        stub = harness.stub(channel)
        call = stub.Watch(common.WatchRequest(topic="service.status"), metadata=harness.read_meta)
        first = await call.read()
        assert isinstance(first, common.WatchFrame)
        assert first.sequence == 1
        results = await asyncio.gather(
            *(
                stub.ReloadConfig(
                    common.ReloadConfigRequest(request_id=f"c-{index}"),
                    metadata=harness.reload_meta,
                )
                for index in range(5)
            )
        )
        assert {item.result for item in results} <= {
            common.RELOAD_UNCHANGED,
            common.RELOAD_APPLIED,
            common.RELOAD_FAILED,
            common.RELOAD_RESTART_REQUIRED,
        }
        call.cancel()
        await channel.close()
    finally:
        await _close(harness)


@pytest.mark.parametrize("module", ["commander", "gateway", "storage", "data_generator", "sink"])
async def test_missing_or_wrong_credentials_are_rejected(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = await _build(module, monkeypatch)
    try:
        channel = harness.channel()
        stub = harness.stub(channel)
        with pytest.raises(grpc.RpcError) as anonymous:
            await stub.GetConfig(common.Empty(), timeout=5)
        assert anonymous.value.code() == grpc.StatusCode.UNAUTHENTICATED
        with pytest.raises(grpc.RpcError) as denied_reload:
            await stub.ReloadConfig(
                common.ReloadConfigRequest(request_id="x"), metadata=harness.read_meta, timeout=5
            )
        assert denied_reload.value.code() in (
            grpc.StatusCode.PERMISSION_DENIED,
            grpc.StatusCode.UNAUTHENTICATED,
        )
        with pytest.raises(grpc.RpcError) as denied_watch:
            call = stub.Watch(common.WatchRequest(topic="service.status"), timeout=5)
            await call.read()
        assert denied_watch.value.code() == grpc.StatusCode.UNAUTHENTICATED
        await channel.close()
    finally:
        await _close(harness)


@pytest.mark.parametrize("module", ["commander", "gateway", "storage", "data_generator"])
async def test_revoked_credentials_end_the_watch_stream(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = await _build(module, monkeypatch)
    try:
        channel = harness.channel()
        stub = harness.stub(channel)
        call = stub.Watch(common.WatchRequest(topic="service.status"), metadata=harness.read_meta)
        first = await call.read()
        assert isinstance(first, common.WatchFrame)
        assert first.sequence == 1
        harness.revoke()
        harness.control.rehash("z" * 64)
        await stub.ReloadConfig(
            common.ReloadConfigRequest(request_id="revoke-trigger"),
            metadata=harness.reload_meta,
            timeout=5,
        )
        with pytest.raises(grpc.RpcError):
            await asyncio.wait_for(call.read(), timeout=5)
        await channel.close()
    finally:
        await _close(harness)


@pytest.mark.parametrize("module", MODULES)
async def test_cli_common_active_hash_and_authorized_reload(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """经真实 CLI 和六种服务核对活动代次，独立角色凭据不可越权。"""
    harness = await _build(module, monkeypatch)
    service_id = SERVICE_IDS[module]
    target = {
        "endpoint": f"127.0.0.1:{harness.port}",
        "auth_token_ref": "TEST_COMMON_CLI_TOKEN",
        "rpc_timeout": 5,
    }
    monkeypatch.setenv("TEST_COMMON_CLI_QUERY", READ_TOKEN)
    if module in {"collector", "sink"}:
        target["query_token_ref"] = "TEST_COMMON_CLI_QUERY"
    monkeypatch.setenv("WIND_HUB_CLI_SERVICE_TARGETS", json.dumps({service_id: target}))

    async def invoke(
        method: str, *, token: str = READ_TOKEN, code: int = 0, **request: str
    ) -> dict[str, Any]:
        monkeypatch.setenv("TEST_COMMON_CLI_TOKEN", token)
        args = ["call", service_id, method, "--request", json.dumps(request)]
        result = await asyncio.to_thread(CliRunner().invoke, app, args)
        assert token not in result.output and READ_TOKEN not in result.output
        assert result.exit_code == code, (result.output, result.exception)
        if code == 2:
            assert "PERMISSION_DENIED" in result.output
            return {}
        (line,) = [line for line in result.output.splitlines() if line.startswith("{")]
        return dict(json.loads(line))

    try:
        assert (await invoke("GetServiceInfo"))["service_id"] == service_id
        assert "ReloadConfig" in (await invoke("GetCapabilities"))["rpc_names"]
        assert (await invoke("GetServiceStatus"))["config_hash"] == "a" * 64
        assert (await invoke("GetConfig"))["config_hash"] == "a" * 64
        metrics = await invoke("GetMetrics")
        assert isinstance(metrics["metrics"], list)
        if module == "data_generator":
            assert metrics["metrics"][0]["value"] == 7
        assert (await invoke("GetEvents"))["events"] == []
        if module == "gateway":
            await invoke("Diagnose", code=2)
        report = await invoke("Diagnose", token=RELOAD_TOKEN if module == "gateway" else READ_TOKEN)
        assert report["overall_status"]
        assert not harness.control.activations
        assert (await invoke("GetConfig"))["config_hash"] == "a" * 64
        emit = rpc_commands._output

        def interrupt(frame: Any, tokens: tuple[str, ...]) -> None:
            emit(frame, tokens)
            raise KeyboardInterrupt

        with monkeypatch.context() as patch:
            patch.setattr(rpc_commands, "_output", interrupt)
            frame = await invoke("Watch", topic="service.status", code=130)
        assert frame["config_hash"] == "a" * 64
        assert frame["topic"] == "service.status" and frame["sequence"] == "1"
        assert frame["data"]["@type"].endswith("/windhub.common.GetServiceStatusResponse")
        assert frame["data"]["config_hash"] == frame["config_hash"]
        if module in {"collector", "sink"}:
            # 发现成功不能让只读身份获得配置权限。
            await invoke("ReloadConfig", request_id="read-only", code=2)
            assert not harness.control.activations
        for mode, candidate, expected, active in (
            ("normal", "a", "RELOAD_UNCHANGED", "a"),
            ("normal", "b", "RELOAD_APPLIED", "b"),
            ("fail", "c", "RELOAD_FAILED", "b"),
            ("restart", "c", "RELOAD_RESTART_REQUIRED", "b"),
        ):
            harness.control.mode = mode
            harness.control.rehash(candidate * 64)
            reply = await invoke("ReloadConfig", token=RELOAD_TOKEN, request_id=expected)
            assert reply["result"] == expected
            assert reply["config_hash"] == active * 64
            assert (await invoke("GetConfig"))["config_hash"] == active * 64
            assert (await invoke("GetServiceStatus"))["config_hash"] == active * 64
        assert harness.control.activations == ["b" * 64]
    finally:
        await _close(harness)


@pytest.mark.parametrize("module", MODULES)
async def test_slow_status_reader_converges_without_fabricated_gap(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """暂停消费时连续切换配置。状态流允许合并未观测的变化，已发帧必须连续。"""
    harness = await _build(module, monkeypatch)
    try:
        async with harness.channel() as channel:
            stub = harness.stub(channel)
            request = common.WatchRequest(topic="service.status", min_emit_interval_ms=250)
            stream = stub.Watch(request, metadata=harness.read_meta, timeout=10)
            try:
                first = await stream.read()
                assert isinstance(first, common.WatchFrame)
                assert first.sequence == 1 and first.config_hash == "a" * 64
                hashes = [char * 64 for char in "bcdef"]
                for index, revision in enumerate(hashes):
                    harness.control.rehash(revision)
                    reply = await stub.ReloadConfig(
                        common.ReloadConfigRequest(request_id=f"slow-{index}"),
                        metadata=harness.reload_meta,
                        timeout=3,
                    )
                    assert reply.result == common.RELOAD_APPLIED
                    assert reply.config_hash == revision
                await asyncio.sleep(0.55)
                previous = -1
                for sequence in range(2, len(hashes) + 2):
                    current = await stream.read()
                    assert isinstance(current, common.WatchFrame)
                    assert current.runtime_instance_id == first.runtime_instance_id
                    assert current.sequence == sequence and current.HasField("emitted_at")
                    assert current.WhichOneof("content") == "data"
                    payload = common.GetServiceStatusResponse()
                    assert current.data.Unpack(payload)
                    assert current.config_hash == payload.config_hash
                    position = hashes.index(current.config_hash)
                    assert position > previous
                    previous = position
                    if position == len(hashes) - 1:
                        break
                assert previous == len(hashes) - 1
            finally:
                stream.cancel()
            resumed = stub.Watch(request, metadata=harness.read_meta, timeout=5)
            try:
                final = await resumed.read()
                assert isinstance(final, common.WatchFrame)
                assert final.sequence == 1 and final.config_hash == hashes[-1]
                assert final.runtime_instance_id == first.runtime_instance_id
                assert harness.control.activations == hashes
            finally:
                resumed.cancel()
    finally:
        await _close(harness)


@pytest.mark.parametrize("module", ["commander", "storage", "sink"])
async def test_diagnose_uses_only_read_operations(
    module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """通过正式 RPC 核对完整依赖调用序列，禁止提交、重放、交付启停和配置换代。"""
    recovering = PropertyMock(return_value=True)
    if module == "commander":
        port = Mock(spec_set=cast(CommanderService, _StubCommanderService()))
        port.health.return_value = _StubCommanderHealth()
        expected = {
            "command_journal": "PASS",
            "control_dispatcher": "PASS",
            "persistence": "PASS",
        }
        overall = "READY"
    elif module == "storage":
        port = Mock(spec_set=cast(KafkaStorageConsumer, _StubConsumer()))
        type(port).recovering = recovering
        expected = {"kafka_commit_and_replay": "RECOVERING"}
        overall = "DEGRADED"
    else:
        port = Mock(spec_set=cast(SinkRuntime, _StubSinkRuntime()))
        port.plan = _StubSinkRuntime.plan
        port.diagnose = AsyncMock(
            return_value={
                "source_nats": {"status": "PASS", "detail": "connected"},
                "target": {"status": "NOT_RUN", "detail": "no probe write"},
            }
        )
        expected = {"source_nats": "PASS", "target": "NOT_RUN"}
        overall = "UNKNOWN"
    harness = await _build(module, monkeypatch, diagnostic_port=port)
    try:
        async with harness.channel() as channel:
            stub = harness.stub(channel)
            options: dict[str, Any] = {"metadata": harness.read_meta, "timeout": 5}
            before = await stub.GetConfig(common.Empty(), **options)
            activations = tuple(harness.control.activations)
            report = await stub.Diagnose(common.DiagnoseRequest(), **options)
            assert report.overall_status == overall
            assert len(report.stages) == len(expected)
            assert {s.stage: s.status for s in report.stages} == expected
            assert all(s.HasField("observed_at") for s in report.stages)
            if module == "commander":
                assert port.mock_calls == [call.health()]
            elif module == "storage":
                assert recovering.mock_calls == [call()]
                assert not port.mock_calls
            else:
                assert port.mock_calls == [call.diagnose("")]
                port.diagnose.assert_awaited_once_with("")
                assert report.limitations
                assert all(s.source == "sink.worker.read_only" for s in report.stages)
            assert await stub.GetConfig(common.Empty(), **options) == before
            assert tuple(harness.control.activations) == activations
    finally:
        await _close(harness)
