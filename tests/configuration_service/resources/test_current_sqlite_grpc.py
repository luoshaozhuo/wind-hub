"""Real gRPC smoke for the current SQLite-backed Configuration service."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple

import grpc
import pytest
from typer.testing import CliRunner

from cli.main import app
from configuration_service.server import (
    ConfigurationCommonService,
    ConfigurationRpcService,
)
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config
from contracts import configuration_pb2_grpc as config_rpc

SEED = Path(__file__).resolve().parents[3] / "deploy" / "windhub_configuration.sqlite3"
ADMIN_TOKEN = "current-configuration-admin-token"
pytestmark = pytest.mark.module
LiveConfiguration = tuple[
    config_rpc.ConfigurationServiceStub,
    common_rpc.CommonServiceStub,
    str,
]


class _CallDetails(NamedTuple):
    method: str
    timeout: float | None
    metadata: Sequence[tuple[str, str | bytes]] | None
    credentials: Any
    wait_for_ready: bool | None
    compression: Any


class _AttachBearer(
    grpc.UnaryUnaryClientInterceptor,
    grpc.UnaryStreamClientInterceptor,
    grpc.StreamUnaryClientInterceptor,
    grpc.StreamStreamClientInterceptor,
):
    """Attach the administrator Bearer token to every call on the channel."""

    def __init__(self, token: str) -> None:
        self._extra = (("authorization", f"Bearer {token}"),)

    def _details(self, details: grpc.ClientCallDetails) -> _CallDetails:
        return _CallDetails(
            method=details.method,
            timeout=details.timeout,
            metadata=tuple(details.metadata or ()) + self._extra,
            credentials=details.credentials,
            wait_for_ready=details.wait_for_ready,
            compression=details.compression,
        )

    def intercept_unary_unary(
        self,
        continuation: Callable[..., Any],
        client_call_details: grpc.ClientCallDetails,
        request: Any,
    ) -> Any:
        return continuation(self._details(client_call_details), request)

    def intercept_unary_stream(
        self,
        continuation: Callable[..., Any],
        client_call_details: grpc.ClientCallDetails,
        request: Any,
    ) -> Any:
        return continuation(self._details(client_call_details), request)

    def intercept_stream_unary(
        self,
        continuation: Callable[..., Any],
        client_call_details: grpc.ClientCallDetails,
        request_iterator: Any,
    ) -> Any:
        return continuation(self._details(client_call_details), request_iterator)

    def intercept_stream_stream(
        self,
        continuation: Callable[..., Any],
        client_call_details: grpc.ClientCallDetails,
        request_iterator: Any,
    ) -> Any:
        return continuation(self._details(client_call_details), request_iterator)


@pytest.fixture
def live_configuration(
    migrated_seed: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[LiveConfiguration]:
    """Serve a Schema 2.1.0 copy of the shipped SQLite seed through actual gRPC."""
    database = tmp_path / "configuration.sqlite3"
    shutil.copyfile(migrated_seed, database)
    executor = ThreadPoolExecutor(max_workers=4)
    server = grpc.server(executor)
    owner = ConfigurationRpcService(database, ADMIN_TOKEN)
    config_rpc.add_ConfigurationServiceServicer_to_server(owner, server)
    bootstrap = config.ConfigurationBootstrapConfig(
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
            database=database,
            lock=owner._lock,
            admin_token=ADMIN_TOKEN,
            bootstrap_loader=lambda: (bootstrap, ("immutable-bootstrap",)),
            on_page_limit=owner.set_page_limit,
        ),
        server,
    )
    port = server.add_insecure_port("127.0.0.1:0")
    assert port > 0
    server.start()
    channel = grpc.insecure_channel(f"127.0.0.1:{port}")
    monkeypatch.setenv("WIND_HUB_CONFIGURATION_ADMIN_TOKEN", ADMIN_TOKEN)
    try:
        grpc.channel_ready_future(channel).result(timeout=10)
        yield (
            config_rpc.ConfigurationServiceStub(
                grpc.intercept_channel(channel, _AttachBearer(ADMIN_TOKEN))
            ),
            common_rpc.CommonServiceStub(channel),
            f"127.0.0.1:{port}",
        )
    finally:
        channel.close()
        server.stop(grace=0).wait(timeout=10)
        executor.shutdown(wait=True)


def test_shipped_database_info_and_check_via_real_rpc(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, common_stub, _ = live_configuration
    info = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    assert info.ready
    assert info.schema_version == "2.1.0"
    check = configuration.CheckDatabase(common.Empty(), timeout=20)
    assert check.integrity_ok, check.errors
    assert check.foreign_keys_ok, check.errors
    assert check.schema_complete, check.errors
    service = common_stub.GetServiceInfo(common.Empty(), timeout=10)
    assert service.service_id == "configuration"
    status = common_stub.GetServiceStatus(common.Empty(), timeout=10)
    assert status.health == "READY", status
    advertised = set(common_stub.GetCapabilities(common.Empty(), timeout=10).rpc_names)
    declared = {
        method.name
        for descriptor in (config.DESCRIPTOR, common.DESCRIPTOR)
        for service_descriptor in descriptor.services_by_name.values()
        for method in service_descriptor.methods
    }
    assert advertised == declared


def test_configuration_rejects_nonexistent_runtime_identity_via_real_rpc(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    with pytest.raises(grpc.RpcError) as error:
        configuration.GetServiceRuntimeConfig(
            config.GetServiceRuntimeConfigRequest(
                service_id="__nonexistent_e2e_identity__",
                service_type=config.SERVICE_COLLECTOR,
            ),
            timeout=10,
        )
    assert error.value.code() == grpc.StatusCode.NOT_FOUND


def test_configuration_read_rpc_does_not_change_global_hash(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    before = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    configuration.CheckDatabase(common.Empty(), timeout=20)
    after = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    assert after.config_hash == before.config_hash
    assert after.schema_version == before.schema_version


def test_database_export_restore_roundtrip_via_real_rpc(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    before = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    chunks = list(configuration.ExportDatabase(common.Empty(), timeout=60))
    assert len(chunks) >= 2
    assert chunks[0].WhichOneof("content") == "header"
    assert all(item.WhichOneof("content") == "data" for item in chunks[1:])
    header = chunks[0].header
    payload = b"".join(item.data for item in chunks[1:])
    assert len(payload) == header.total_size_bytes
    assert hashlib.sha256(payload).hexdigest() == header.sha256_hex
    assert header.schema_version == "2.1.0"
    restored = configuration.RestoreDatabase(iter(chunks), timeout=60)
    assert restored.restored
    assert restored.schema_version == "2.1.0"
    assert "reload" in restored.message.lower()
    after = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    assert after.config_hash == before.config_hash
    check = configuration.CheckDatabase(common.Empty(), timeout=20)
    assert check.integrity_ok and check.foreign_keys_ok and check.schema_complete


def test_database_restore_rejects_invalid_stream_without_mutation(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    before = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    with pytest.raises(grpc.RpcError) as error:
        configuration.RestoreDatabase(
            iter([config.DatabaseChunk(data=b"not a valid database stream")]),
            timeout=10,
        )
    assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    after = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    assert after.config_hash == before.config_hash
    assert configuration.CheckDatabase(common.Empty(), timeout=20).integrity_ok


def test_cli_export_restore_and_recheck_via_real_grpc(
    live_configuration: LiveConfiguration, tmp_path: Path
) -> None:
    _, _, endpoint = live_configuration
    runner = CliRunner()
    info = runner.invoke(app, ["config", "db-info", "--endpoint", endpoint])
    assert info.exit_code == 0, info.output
    assert json.loads(info.output)["ready"] is True

    backup = tmp_path / "backup.sqlite3"
    exported = runner.invoke(
        app,
        ["config", "export", "--output", str(backup), "--endpoint", endpoint],
    )
    assert exported.exit_code == 0, exported.output
    manifest = json.loads(exported.output)
    assert manifest["bytes"] == backup.stat().st_size
    assert manifest["sha256"] == hashlib.sha256(backup.read_bytes()).hexdigest()

    unauthorized = runner.invoke(
        app, ["config", "restore", "--source", str(backup), "--endpoint", endpoint]
    )
    assert unauthorized.exit_code != 0
    assert "requires explicit --yes" in unauthorized.output

    restored = runner.invoke(
        app,
        [
            "config",
            "restore",
            "--source",
            str(backup),
            "--endpoint",
            endpoint,
            "--yes",
        ],
    )
    assert restored.exit_code == 0, restored.output
    assert json.loads(restored.output)["restored"] is True

    check = runner.invoke(app, ["config", "check", "--endpoint", endpoint])
    assert check.exit_code == 0, check.output
    assert json.loads(check.output)["schema_complete"] is True


def test_source_resource_crud_and_hash_evolution_over_actual_grpc(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    key = config.ResourceKey(
        type=config.RESOURCE_PT_GROUP,
        key_fields=[
            config.ScalarField(
                column="group",
                value=common.ScalarValue(string_value="d12-isolated-e2e-test-group"),
            )
        ],
    )
    create = configuration.UpdateResources(
        config.UpdateResourcesRequest(
            request_id="d12-pt-group-create",
            mutations=[
                config.ResourceMutation(
                    action=config.MUTATION_CREATE,
                    key=key,
                    record=config.ResourceRecord(
                        type=config.RESOURCE_PT_GROUP,
                        fields=[
                            config.ScalarField(
                                column="description",
                                value=common.ScalarValue(string_value="initial"),
                            )
                        ],
                    ),
                )
            ],
        ),
        timeout=10,
    )
    assert len(create.results) == 1 and create.results[0].result == "CREATED"
    read = configuration.GetSourceResource(config.GetSourceResourceRequest(key=key), timeout=10)
    assert {field.column: field.value.string_value for field in read.resource.fields}[
        "description"
    ] == "initial"

    updated = configuration.UpdateResources(
        config.UpdateResourcesRequest(
            request_id="d12-pt-group-update",
            mutations=[
                config.ResourceMutation(
                    action=config.MUTATION_UPDATE,
                    key=key,
                    record=config.ResourceRecord(
                        type=config.RESOURCE_PT_GROUP,
                        fields=[
                            config.ScalarField(
                                column="description",
                                value=common.ScalarValue(string_value="revised"),
                            )
                        ],
                    ),
                )
            ],
        ),
        timeout=10,
    )
    assert updated.results[0].result == "UPDATED"
    listed = configuration.ListSourceResources(
        config.ListSourceResourcesRequest(
            type=config.RESOURCE_PT_GROUP,
            filters=[
                config.FieldPredicate(
                    field_name="group",
                    equal_to=common.ScalarValue(string_value="d12-isolated-e2e-test-group"),
                )
            ],
            page_size=10,
        ),
        timeout=10,
    )
    assert len(listed.resources) == 1

    deleted = configuration.UpdateResources(
        config.UpdateResourcesRequest(
            request_id="d12-pt-group-delete",
            mutations=[
                config.ResourceMutation(
                    action=config.MUTATION_DELETE,
                    key=key,
                )
            ],
        ),
        timeout=10,
    )
    assert deleted.results[0].result == "DELETED"
    with pytest.raises(grpc.RpcError) as absent:
        configuration.GetSourceResource(config.GetSourceResourceRequest(key=key), timeout=10)
    assert absent.value.code() == grpc.StatusCode.NOT_FOUND
    assert configuration.CheckDatabase(common.Empty(), timeout=20).integrity_ok


def test_view_content_change_moves_the_global_hash_via_real_grpc(
    live_configuration: LiveConfiguration,
) -> None:
    """正式 View 内容变化必须改变全局 Hash（§8.3 View 作用域哈希契约）。"""
    configuration, _, _ = live_configuration
    sink_key = config.ResourceKey(
        type=config.RESOURCE_INST_SINK,
        key_fields=[
            config.ScalarField(column="id", value=common.ScalarValue(string_value="ems_redis"))
        ],
    )
    start = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    updated = configuration.UpdateResources(
        config.UpdateResourcesRequest(
            request_id="d12-sink-description-hash",
            mutations=[
                config.ResourceMutation(
                    action=config.MUTATION_UPDATE,
                    key=sink_key,
                    record=config.ResourceRecord(
                        type=config.RESOURCE_INST_SINK,
                        fields=[
                            config.ScalarField(
                                column="description",
                                value=common.ScalarValue(string_value="hash-visible-change"),
                            )
                        ],
                    ),
                )
            ],
        ),
        timeout=10,
    )
    assert updated.results[0].result == "UPDATED"
    assert updated.config_hash != start.config_hash
    after = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    assert after.config_hash == updated.config_hash  # 同一状态的 Hash 必须可复现一致


def test_update_resources_is_all_or_nothing_over_actual_grpc(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    group_key = config.ResourceKey(
        type=config.RESOURCE_PT_GROUP,
        key_fields=[
            config.ScalarField(
                column="group",
                value=common.ScalarValue(string_value="d12-atomic-e2e-test-group"),
            )
        ],
    )
    missing_key = config.ResourceKey(
        type=config.RESOURCE_PT_GROUP,
        key_fields=[
            config.ScalarField(
                column="group",
                value=common.ScalarValue(string_value="d12-never-created-group"),
            )
        ],
    )
    start = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    with pytest.raises(grpc.RpcError) as refused:
        configuration.UpdateResources(
            config.UpdateResourcesRequest(
                request_id="d12-pt-group-atomic",
                mutations=[
                    config.ResourceMutation(
                        action=config.MUTATION_CREATE,
                        key=group_key,
                        record=config.ResourceRecord(
                            type=config.RESOURCE_PT_GROUP,
                            fields=[
                                config.ScalarField(
                                    column="description",
                                    value=common.ScalarValue(string_value="must roll back"),
                                )
                            ],
                        ),
                    ),
                    config.ResourceMutation(action=config.MUTATION_DELETE, key=missing_key),
                ],
            ),
            timeout=10,
        )
    assert refused.value.code() in (
        grpc.StatusCode.NOT_FOUND,
        grpc.StatusCode.INVALID_ARGUMENT,
        grpc.StatusCode.FAILED_PRECONDITION,
    )
    # 任一 mutation 失败则整笔回滚：前一个 CREATE 不得残留，全局 Hash 不得变化。
    after = configuration.GetDatabaseInfo(common.Empty(), timeout=10)
    assert after.config_hash == start.config_hash
    with pytest.raises(grpc.RpcError) as absent:
        configuration.GetSourceResource(config.GetSourceResourceRequest(key=group_key), timeout=10)
    assert absent.value.code() == grpc.StatusCode.NOT_FOUND


def test_readonly_view_resource_and_invalid_cursor_via_grpc(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    first = configuration.ListResources(
        config.ListResourcesRequest(view=config.VIEW_DEV_FARM, page_size=1),
        timeout=10,
    )
    assert first.resources, "the shipped SQLite seed has no Farm"
    assert len(first.resources) == 1
    farm = next(
        field.value.string_value for field in first.resources[0].fields if field.column == "farm_id"
    )
    assert farm
    selected = configuration.GetResource(
        config.GetResourceRequest(
            key=config.ViewKey(
                view=config.VIEW_DEV_FARM,
                key_fields=[
                    config.ScalarField(
                        column="farm_id",
                        value=common.ScalarValue(string_value=farm),
                    )
                ],
            )
        ),
        timeout=10,
    )
    assert selected.resource.view == config.VIEW_DEV_FARM
    with pytest.raises(grpc.RpcError) as invalid:
        configuration.ListResources(
            config.ListResourcesRequest(
                view=config.VIEW_DEV_FARM,
                page_size=1,
                page_token="tampered-page-token",
            ),
            timeout=10,
        )
    assert invalid.value.code() == grpc.StatusCode.INVALID_ARGUMENT


def test_admin_bearer_is_required_for_management_rpcs(
    live_configuration: LiveConfiguration,
) -> None:
    """收敛契约（Contracts 设计 v1_53）：管理 RPC 仅收管理员 Bearer，业务读免令牌。"""
    configuration, _, endpoint = live_configuration
    raw = grpc.insecure_channel(endpoint)
    try:
        grpc.channel_ready_future(raw).result(timeout=10)
        anonymous = config_rpc.ConfigurationServiceStub(raw)
        with pytest.raises(grpc.RpcError) as denied:
            anonymous.ListResources(
                config.ListResourcesRequest(view=config.VIEW_DEV_FARM, page_size=1),
                timeout=10,
            )
        assert denied.value.code() == grpc.StatusCode.UNAUTHENTICATED

        wrong = config_rpc.ConfigurationServiceStub(raw)
        with pytest.raises(grpc.RpcError) as refused:
            wrong.ListResources(
                config.ListResourcesRequest(view=config.VIEW_DEV_FARM, page_size=1),
                timeout=10,
                metadata=(("authorization", "Bearer wrong-token"),),
            )
        assert refused.value.code() == grpc.StatusCode.UNAUTHENTICATED

        with pytest.raises(grpc.RpcError) as export_denied:
            list(anonymous.ExportDatabase(common.Empty(), timeout=10))
        assert export_denied.value.code() == grpc.StatusCode.UNAUTHENTICATED

        # 业务冷启动读取与健康查询不需要管理员令牌：未知身份按 NOT_FOUND
        # 而非 UNAUTHENTICATED 拒绝，证明鉴权未拦截业务读。
        with pytest.raises(grpc.RpcError) as unknown:
            anonymous.GetServiceRuntimeConfig(
                config.GetServiceRuntimeConfigRequest(
                    service_id="__nonexistent_e2e_identity__",
                    service_type=config.SERVICE_COLLECTOR,
                ),
                timeout=10,
            )
        assert unknown.value.code() == grpc.StatusCode.NOT_FOUND
    finally:
        raw.close()


def test_common_get_config_reload_watch_bootstrap_semantics(
    live_configuration: LiveConfiguration,
) -> None:
    """Configuration 自身的 GetConfig/ReloadConfig/Watch 真实行为（§7.1/§7.3）。"""
    _, _, endpoint = live_configuration
    raw = grpc.intercept_channel(grpc.insecure_channel(endpoint), _AttachBearer(ADMIN_TOKEN))
    try:
        grpc.channel_ready_future(raw).result(timeout=10)
        common_admin = common_rpc.CommonServiceStub(raw)

        applied = common_admin.GetConfig(common.Empty(), timeout=10)
        bootstrap = config.ConfigurationBootstrapConfig()
        assert applied.applied_config.Unpack(bootstrap)
        assert bootstrap.service_id == "configuration"
        assert bootstrap.hostname == "configuration"
        # 脱敏：公开 Bootstrap 契约不含私有文件路径字段。
        assert "sqlite_path" not in config.ConfigurationBootstrapConfig.DESCRIPTOR.fields_by_name
        assert len(applied.config_hash) == 64
        assert applied.HasField("config_loaded_at")

        reload = common_admin.ReloadConfig(
            common.ReloadConfigRequest(request_id="bootstrap-reload-1"), timeout=10
        )
        assert reload.result == common.RELOAD_UNCHANGED  # 无 Bootstrap 变化不得重建
        assert reload.config_hash == applied.config_hash

        stream = common_admin.Watch(common.WatchRequest(topic="service.status"), timeout=10)
        first = next(iter(stream))
        assert first.topic == "service.status"
        assert first.sequence == 1
        assert first.runtime_instance_id
        assert first.config_hash == applied.config_hash
        payload = common.GetServiceStatusResponse()
        assert first.data.Unpack(payload)
        assert payload.health == "READY"
        stream.cancel()  # 取消订阅必须及时释放观察者资源
    finally:
        raw.close()


def test_common_reload_requires_request_id_and_admin(
    live_configuration: LiveConfiguration,
) -> None:
    _, _, endpoint = live_configuration
    raw = grpc.insecure_channel(endpoint)
    try:
        grpc.channel_ready_future(raw).result(timeout=10)
        anonymous = common_rpc.CommonServiceStub(raw)
        with pytest.raises(grpc.RpcError) as denied:
            anonymous.ReloadConfig(common.ReloadConfigRequest(request_id="no-token"), timeout=10)
        assert denied.value.code() == grpc.StatusCode.UNAUTHENTICATED
        authorized = common_rpc.CommonServiceStub(
            grpc.intercept_channel(raw, _AttachBearer(ADMIN_TOKEN))
        )
        with pytest.raises(grpc.RpcError) as invalid:
            authorized.ReloadConfig(common.ReloadConfigRequest(request_id=""), timeout=10)
        assert invalid.value.code() == grpc.StatusCode.INVALID_ARGUMENT
        with pytest.raises(grpc.RpcError) as topic:
            next(iter(authorized.Watch(common.WatchRequest(topic="unknown.topic"), timeout=10)))
        assert topic.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    finally:
        raw.close()
