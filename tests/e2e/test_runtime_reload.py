"""D10 explicit Configuration UpdateResources -> Reload -> rollback boundary.

The test changes only a preapproved task in a disposable Configuration project,
never updates a vendor database or a production service.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config
from contracts import configuration_pb2_grpc as config_rpc
from contracts import service_config_control_pb2 as reload_pb
from contracts import service_config_control_pb2_grpc as reload_rpc
from tests.e2e.conftest import docker_inspect, require_token

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.reload,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _auth(token_env: str) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {require_token(token_env)}"),)


def _key(case: dict[str, Any]) -> config.ResourceKey:
    assert case["resource_type"] in {
        "RESOURCE_TASK_COLLECTOR",
        "RESOURCE_TASK_GATEWAY",
        "RESOURCE_TASK_DELIVERY",
    }
    assert case["key_fields"], "must select exactly one isolated test task"
    return config.ResourceKey(
        type=config.ResourceType.Value(case["resource_type"]),
        key_fields=[
            config.ScalarField(
                column=name,
                value=common.ScalarValue(string_value=value),
            )
            for name, value in case["key_fields"].items()
        ],
    )


def _enabled(
    configuration: config_rpc.ConfigurationServiceStub,
    key: config.ResourceKey,
    metadata: tuple[tuple[str, str], ...],
) -> bool:
    record = configuration.GetSourceResource(
        config.GetSourceResourceRequest(key=key), metadata=metadata, timeout=10
    ).resource
    values = [field.value for field in record.fields if field.column == "enabled"]
    assert (
        len(values) == 1 and values[0].WhichOneof("kind") == "bool_value"
    ), "target task must expose a writable enabled field"
    return values[0].bool_value


def _toggle(
    stub: config_rpc.ConfigurationServiceStub,
    key: config.ResourceKey,
    expected_revision: int,
    desired: bool,
    metadata: tuple[tuple[str, str], ...],
) -> int:
    result = stub.UpdateResources(
        config.UpdateResourcesRequest(
            request_id=str(uuid4()),
            expected_revision=expected_revision,
            mutations=[
                config.ResourceMutation(
                    action=config.MUTATION_SET_ENABLED,
                    key=key,
                    record=config.ResourceRecord(
                        type=key.type,
                        fields=[
                            config.ScalarField(
                                column="enabled",
                                value=common.ScalarValue(bool_value=desired),
                            )
                        ],
                    ),
                )
            ],
        ),
        metadata=metadata,
        timeout=20,
    )
    assert result.revision == expected_revision + 1
    return result.revision


def _status(
    stub: common_rpc.CommonServiceStub, metadata: tuple[tuple[str, str], ...]
) -> common.GetServiceStatusResponse:
    return stub.GetServiceStatus(common.Empty(), metadata=metadata, timeout=10)


def _reload(
    stub: reload_rpc.ServiceConfigControlStub,
    metadata: tuple[tuple[str, str], ...],
) -> reload_pb.ReloadConfigResponse:
    return stub.ReloadConfig(
        reload_pb.ReloadConfigRequest(request_id=str(uuid4())),
        metadata=metadata,
        timeout=30,
    )


def _await_revision(
    stub: common_rpc.CommonServiceStub,
    metadata: tuple[tuple[str, str], ...],
    revision: int,
) -> common.GetServiceStatusResponse:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        status = _status(stub, metadata)
        if status.config_revision == revision:
            return status
        time.sleep(0.5)
    raise AssertionError(f"business did not observe explicit config revision {revision}")


def test_task_mutation_only_activates_after_explicit_reload_and_can_restore(
    live_e2e: dict[str, Any], evidence_dir: Path
) -> None:
    case = live_e2e["reload_case"]
    config_owner = live_e2e["configuration"]
    business = live_e2e["services"][case["business_service"]]
    docker_inspect(config_owner["container"], live_e2e["configuration_project"])
    docker_inspect(business["container"], live_e2e["business_project"])
    assert case["business_service"] in {
        "collector-realtime",
        "collector-reliable",
        "gateway-g1",
        "gateway-g2",
    }
    assert case["original_enabled"] is True
    configuration_meta = _auth(config_owner["token_env"])
    business_meta = _auth(business["token_env"])
    key = _key(case)

    with (
        grpc.insecure_channel(config_owner["endpoint"]) as config_channel,
        grpc.insecure_channel(business["endpoint"]) as business_channel,
    ):
        configuration = config_rpc.ConfigurationServiceStub(config_channel)
        common_service = common_rpc.CommonServiceStub(business_channel)
        reload_service = reload_rpc.ServiceConfigControlStub(business_channel)
        original = _enabled(configuration, key, configuration_meta)
        assert original is True, "approved test task must start enabled"
        before = configuration.GetDatabaseInfo(
            common.Empty(), metadata=configuration_meta, timeout=10
        )
        status_before = _status(common_service, business_meta)
        assert status_before.config_revision == before.config_revision

        changed_revision: int | None = None
        try:
            changed_revision = _toggle(
                configuration,
                key,
                before.config_revision,
                False,
                configuration_meta,
            )
            assert not _enabled(configuration, key, configuration_meta)
            # Repository revision advances before a business service reloads.
            passive = _status(common_service, business_meta)
            assert passive.config_revision == status_before.config_revision
            assert passive.config_hash == status_before.config_hash

            applied = _reload(reload_service, business_meta)
            assert applied.result == common.RELOAD_APPLIED, applied
            status_after = _await_revision(
                common_service,
                business_meta,
                changed_revision,
            )
            assert status_after.config_hash != status_before.config_hash
            (evidence_dir / "task-reload.json").write_text(
                json.dumps(
                    {
                        "resource_type": case["resource_type"],
                        "business_service": case["business_service"],
                        "old_revision": before.config_revision,
                        "new_revision": changed_revision,
                        "old_hash": status_before.config_hash,
                        "new_hash": status_after.config_hash,
                        "explicit_reload_result": applied.result,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        finally:
            # A failed assertion must not leave a task disabled in the
            # user-owned isolated project.
            if changed_revision is not None:
                current = configuration.GetDatabaseInfo(
                    common.Empty(), metadata=configuration_meta, timeout=10
                )
                _toggle(
                    configuration,
                    key,
                    current.config_revision,
                    True,
                    configuration_meta,
                )
                assert _enabled(configuration, key, configuration_meta)
                restored = _reload(reload_service, business_meta)
                assert restored.result in {common.RELOAD_APPLIED, common.RELOAD_UNCHANGED}, restored
                final_revision = configuration.GetDatabaseInfo(
                    common.Empty(), metadata=configuration_meta, timeout=10
                ).config_revision
                _await_revision(common_service, business_meta, final_revision)
