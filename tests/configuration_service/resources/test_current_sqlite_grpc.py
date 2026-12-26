"""Real gRPC smoke for the current SQLite-backed Configuration service."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from typing import Any, NamedTuple

import grpc
import pytest
from typer.testing import CliRunner

from cli.main import app
from configuration_service.infrastructure.adapters.inbound.server import (
    ConfigurationCommonService,
    ConfigurationRpcService,
)
from configuration_service.main import _load_bootstrap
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
    isolated_seed: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[LiveConfiguration]:
    """Serve a Schema wind-hub copy of the shipped SQLite seed through actual gRPC."""
    database = tmp_path / "configuration.sqlite3"
    shutil.copyfile(isolated_seed, database)
    executor = ThreadPoolExecutor(max_workers=4)
    server = grpc.server(executor)
    owner = ConfigurationRpcService(database, ADMIN_TOKEN)
    config_rpc.add_ConfigurationServiceServicer_to_server(owner, server)
    bootstrap = tmp_path / "bootstrap.yaml"
    shutil.copyfile(SEED.with_name("configuration.yaml"), bootstrap)
    common_rpc.add_CommonServiceServicer_to_server(
        ConfigurationCommonService(
            service_id="configuration",
            database=database,
            lock=owner._lock,
            admin_token=ADMIN_TOKEN,
            bootstrap_loader=lambda: _load_bootstrap(bootstrap)[1:],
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
    assert info.schema_version == "wind-hub"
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
    assert header.schema_version == "wind-hub"
    restored = configuration.RestoreDatabase(iter(chunks), timeout=60)
    assert restored.restored
    assert restored.schema_version == "wind-hub"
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


def test_all_view_schemas_over_grpc(live_configuration: LiveConfiguration) -> None:
    configuration, _, _ = live_configuration
    catalog = configuration.GetViewSchema(config.GetViewSchemaRequest(), timeout=10)
    expected = set(range(1, 29))
    assert len(catalog.views) == len(expected)
    assert {v.view for v in catalog.views} == expected
    assert len({v.name for v in catalog.views}) == len(expected)
    for view in catalog.views:
        single = configuration.GetViewSchema(
            config.GetViewSchemaRequest(view=view.view), timeout=10
        )
        assert list(single.views) == [view]
        assert view.name == config.ViewType.Name(view.view).removeprefix("VIEW_").lower() + "_view"
        columns = {column.name for column in view.columns}
        assert columns and len(columns) == len(view.columns)
        assert view.logical_key_fields and set(view.logical_key_fields) <= columns
        assert {c.name for c in view.columns if c.sortable} == set(view.logical_key_fields)
    with pytest.raises(grpc.RpcError) as error:
        configuration.GetViewSchema(
            config.GetViewSchemaRequest(view=config.VIEW_TYPE_UNSPECIFIED), timeout=10
        )
    assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT


def test_bootstrap_reload_keeps_last_valid_config(
    live_configuration: LiveConfiguration, tmp_path: Path
) -> None:
    _, _, endpoint = live_configuration
    path = tmp_path / "bootstrap.yaml"
    original = path.read_text(encoding="utf-8")
    changed = original.replace("page_size: 1000", "page_size: 73")
    with grpc.insecure_channel(endpoint) as channel:
        admin = common_rpc.CommonServiceStub(
            grpc.intercept_channel(channel, _AttachBearer(ADMIN_TOKEN))
        )
        before = admin.GetConfig(common.Empty(), timeout=5)
        for n, (text, expected) in enumerate(
            (
                (changed, common.RELOAD_APPLIED),
                (changed, common.RELOAD_UNCHANGED),
                ("secret-test-value: [", common.RELOAD_FAILED),
                (
                    original.replace("service_id: configuration", "service_id: invalid"),
                    common.RELOAD_FAILED,
                ),
                (original.replace("port: 50051", "port: 50052"), common.RELOAD_RESTART_REQUIRED),
            )
        ):
            path.write_text(text, encoding="utf-8")
            result = admin.ReloadConfig(
                common.ReloadConfigRequest(request_id=f"reload-{n}"), timeout=5
            )
            assert result.result == expected and "secret-test-value" not in result.message
            current = admin.GetConfig(common.Empty(), timeout=5)
            assert current.config_hash == result.config_hash == before.config_hash
            active = config.ConfigurationBootstrapConfig()
            assert current.applied_config.Unpack(active)
            assert active.page_size == 73 and active.port == 50051
            if n == 0:
                applied = current
            else:
                assert current == applied


def test_concurrent_mutation_replay_and_lock_conflict(
    live_configuration: LiveConfiguration, tmp_path: Path
) -> None:
    configuration, _, _ = live_configuration
    request = config.UpdateResourcesRequest(request_id="same-transaction")
    create = request.mutations.add(action=config.MUTATION_CREATE)
    create.key.type = create.record.type = config.RESOURCE_PT_GROUP
    create.key.key_fields.add(column="group").value.string_value = "concurrent-group"
    create.record.fields.add(column="description").value.string_value = "first"

    def submit():
        return configuration.UpdateResources(request, timeout=12)

    before = configuration.GetDatabaseInfo(common.Empty(), timeout=5)
    with closing(sqlite3.connect(tmp_path / "configuration.sqlite3")) as database:
        database.execute("BEGIN IMMEDIATE")
        with pytest.raises(grpc.RpcError) as locked:
            submit()
        assert locked.value.code() == grpc.StatusCode.UNAVAILABLE
        database.rollback()
    assert (
        configuration.GetDatabaseInfo(common.Empty(), timeout=5).config_hash == before.config_hash
    )
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(submit) for _ in range(4)]
        replies = [future.result(timeout=15) for future in futures]
    assert replies[0].results[0].result == "CREATED"
    assert all(reply == replies[0] for reply in replies)
    create.record.fields[0].value.string_value = "conflict"
    with pytest.raises(grpc.RpcError) as conflict:
        submit()
    assert conflict.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    assert (
        configuration.GetDatabaseInfo(common.Empty(), timeout=5).config_hash
        == replies[0].config_hash
    )
    read = configuration.GetSourceResource(
        config.GetSourceResourceRequest(key=create.key), timeout=5
    )
    assert {f.column: f.value.string_value for f in read.resource.fields}["description"] == "first"


def test_cli_contract_matches_live_configuration(
    live_configuration: LiveConfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    configuration, _, endpoint = live_configuration
    monkeypatch.setenv(
        "WIND_HUB_CLI_SERVICE_TARGETS",
        json.dumps(
            {
                "configuration": {
                    "endpoint": endpoint,
                    "auth_token_ref": "WIND_HUB_CONFIGURATION_ADMIN_TOKEN",
                    "rpc_timeout": 5,
                }
            }
        ),
    )
    runner = CliRunner()
    info = configuration.GetDatabaseInfo(common.Empty(), timeout=5)
    for method in ("GetConfig", "GetDatabaseInfo"):
        result = runner.invoke(app, ["call", "configuration", method])
        assert result.exit_code == 0, result.output
        assert ADMIN_TOKEN not in result.output
        (reply,) = [json.loads(line) for line in result.output.splitlines() if line.startswith("{")]
        assert reply["config_hash"] == info.config_hash


@pytest.mark.parametrize("identity", ["collector", "127.0.0.1", "configuration.other"])
def test_bootstrap_rejects_foreign_identity(tmp_path: Path, identity: str) -> None:
    path = tmp_path / "bootstrap.yaml"
    seed = SEED.with_name("configuration.yaml").read_text(encoding="utf-8")
    path.write_text(seed.replace("service_id: configuration", f"service_id: {identity}"))
    with pytest.raises(ValueError, match="identity"):
        _load_bootstrap(path)


@pytest.mark.real_service
def test_runtime_dtos_match_the_same_database_revision(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    revision = configuration.GetDatabaseInfo(common.Empty(), timeout=10).config_hash
    assert len(revision) == 64
    for service_id, kind, branch in (
        ("collector", config.SERVICE_COLLECTOR, "collector"),
        ("commander-main", config.SERVICE_COMMANDER, "commander"),
        ("sink-main", config.SERVICE_SINK, "sink"),
        ("storage-main", config.SERVICE_STORAGE, "storage"),
        ("gateway-g1", config.SERVICE_GATEWAY, "gateway"),
        ("data-generator", config.SERVICE_DATA_GENERATOR, "data_generator"),
    ):
        response = configuration.GetServiceRuntimeConfig(
            config.GetServiceRuntimeConfigRequest(service_id=service_id, service_type=kind),
            timeout=10,
        )
        assert response.config_hash == revision
        assert response.service_type == kind
        assert response.service_id == service_id
        assert response.WhichOneof("config") == branch
        dto = getattr(response, branch)
        assert dto.service.service_id == service_id
        assert dto.service.enabled
        if branch == "storage":
            assert any(farm.enabled and farm.farm_id for farm in dto.farms)
        else:
            assert dto.farm.enabled and dto.farm.farm_id


def test_configuration_rejects_unknown_evaluator(
    live_configuration: LiveConfiguration,
) -> None:
    configuration, _, _ = live_configuration
    with pytest.raises(grpc.RpcError) as error:
        configuration.GetServiceRuntimeConfig(
            config.GetServiceRuntimeConfigRequest(
                service_id="ee-01", service_type=config.SERVICE_ENERGY_EVALUATOR
            ),
            timeout=5,
        )
    assert error.value.code() == grpc.StatusCode.NOT_FOUND


def test_evaluator_requires_business_delivery(
    live_configuration: LiveConfiguration, tmp_path: Path
) -> None:
    from contracts import energy_evaluator_config_pb2 as ee

    configuration, _, _ = live_configuration
    request = config.GetServiceRuntimeConfigRequest(
        service_id="ee-01", service_type=config.SERVICE_ENERGY_EVALUATOR
    )
    with sqlite3.connect(tmp_path / "configuration.sqlite3") as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute(
            """INSERT INTO serv_energy_evaluator VALUES
            ('ee-01','configuration','simulation','ee','127.0.0.1',50071,1,?)""",
            (ee.ServiceOptions(queue_limit=32, result_path="/data/ee.db").SerializeToString(),),
        )
        db.execute(
            """INSERT INTO serv_evaluation_basis VALUES
            ('basis','simulation','doc','v1',0,NULL,?)""",
            (
                ee.BasisOptions(
                    title="test",
                    issuer="lab",
                    category="internal",
                    region="local",
                    source_ref="doc",
                ).SerializeToString(),
            ),
        )
        rule = ee.RuleOptions(algorithm_version="1")
        for unit, values in (
            (
                "ms",
                {
                    "pre_ms": 1000,
                    "observe_ms": 21000,
                    "hold_ms": 20000,
                    "stable_ms": 20000,
                    "settling_ms": 500,
                    "tail_ms": 500,
                },
            ),
            (
                "watt",
                {"step_min": 100000, "hold_band": 1000, "noise_band": 1000, "settling_band": 2000},
            ),
            ("meter_per_second", {"wind_min": 5, "wind_max": 15}),
            ("1", {"ti_max": 0.1}),
            ("m/s²", {"trend_max": 0.1}),
        ):
            for name, value in values.items():
                rule.parameters.add(name=name, unit=unit, number=value)
        limit = rule.thresholds.predicate
        limit.variable = "delay_s"
        limit.comparison = "LE"
        limit.threshold.number = 5
        limit.threshold.unit = "s"
        db.execute(
            "INSERT INTO serv_evaluation_rule VALUES ('rule','basis','one','tracking',?)",
            (rule.SerializeToString(),),
        )
        task = ee.TaskOptions(target_scope="device", target_ids=["WTG_SIM01"])
        for role, point, unit in (
            ("target", "sim_active_power_setpoint", "watt"),
            ("actual", "sim_active_power", "watt"),
            ("wind", "wind_speed", "meter_per_second"),
        ):
            task.signal_bindings.add(
                device_id="WTG_SIM01",
                role=role,
                business_point_id=point,
                unit=unit,
                period_ms=1000,
                max_gap_ms=3000,
            )
        db.execute(
            """INSERT INTO task_evaluation VALUES
            ('task','ee-01','rule','power_history_sim-wtg_sim_physical',0,0,?)""",
            (task.SerializeToString(),),
        )
        db.commit()
        with pytest.raises(grpc.RpcError) as error:
            configuration.GetServiceRuntimeConfig(request, timeout=5)
        assert error.value.code() == grpc.StatusCode.FAILED_PRECONDITION
        assert "business" in error.value.details()
        db.row_factory = sqlite3.Row
        delivery = dict(
            db.execute(
                "SELECT * FROM task_delivery WHERE id='power_history_sim-wtg_sim_physical'"
            ).fetchone()
        )
        delivery.update(id="evaluation-history", data_level="business")
        db.execute(
            f"INSERT INTO task_delivery VALUES({','.join('?' for _ in delivery)})",
            tuple(delivery.values()),
        )
        db.execute(
            "UPDATE task_evaluation SET kafka_delivery_id='evaluation-history' WHERE id='task'"
        )
        db.commit()
        dto = configuration.GetServiceRuntimeConfig(request, timeout=5).energy_evaluator
        assert dto.tasks[0].options == task
        assert dto.rules[0].basis_id == dto.bases[0].id == "basis"
        assert dto.sources[0].topic == "windhub-history"
        assert dto.sources[0].cluster_ref == "kafka"
        assert "WTG_SIM01" in dto.sources[0].device_ids
        assert dto.sources[0].point_table_ids
        assert all(v.startswith("pt_") and len(v) == 67 for v in dto.sources[0].point_table_ids)
        import asyncio

        from core.infrastructure.runtime_config import RuntimeBootstrap, get_runtime_config
        from energy_evaluator.infrastructure.adapters.inbound.business import (
            decode_business,
            resolve_sources,
        )
        from tests.support.kafka_wire import build_record, point_entry

        db.execute("UPDATE task_evaluation SET enabled=1 WHERE id='task'")
        db.commit()

        async def resolve():
            boot = RuntimeBootstrap("ee-01", live_configuration[2])
            active = await get_runtime_config(boot, config.SERVICE_ENERGY_EVALUATOR)
            return await resolve_sources(boot, active, ("sink-main",))

        devices = asyncio.run(resolve())["evaluation-history"]
        device = devices["WTG_SIM01"]
        record = build_record(
            [
                point_entry(name, None, quality="not_collected", business_point_id=point, unit=unit)
                for name, (point, unit) in device.points.items()
            ],
            wind_farm_id="simulation",
            device_id="WTG_SIM01",
            data_level="business",
            device_config_id=device.device_config_id,
            point_table_id=device.table_id,
            collector_id=device.collector,
            task_id=next(iter(device.tasks)),
            device_type=device.device_type,
        )
        from core.domain.ordered_record import OrderedRecord
        from tests.support.kafka_wire import encode_record

        record["delivery_id"] = device.delivery_id
        raw = encode_record(record)
        key = b"simulation:WTG_SIM01"
        assert (
            decode_business("simulation", devices, key, raw).record_id
            == OrderedRecord.decode(raw).record_id
        )
        with pytest.raises(ValueError):
            decode_business("simulation", devices, b"wrong", raw)
        record["delivery_id"] = "unbound"
        with pytest.raises(ValueError):
            decode_business("simulation", devices, key, encode_record(record))
        task.signal_bindings[0].unit = "kilowatt"
        db.execute("UPDATE task_evaluation SET options=?", (task.SerializeToString(),))
        db.commit()
        with pytest.raises(grpc.RpcError) as error:
            configuration.GetServiceRuntimeConfig(request, timeout=5)
        assert error.value.code() == grpc.StatusCode.FAILED_PRECONDITION
        assert "unit mismatch" in error.value.details()
