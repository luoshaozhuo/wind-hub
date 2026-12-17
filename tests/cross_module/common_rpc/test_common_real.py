"""INT-11: nine Common RPCs against actual isolated business processes."""

from __future__ import annotations

import hmac
import json
import math
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as common_rpc
from tests.e2e.conftest import require_token

pytestmark = [
    pytest.mark.cross_module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.slow,
]

_ROLES = (
    "configuration",
    "collector",
    "sink",
    "storage",
    "commander",
    "gateway_g1",
    "gateway_g2",
    "generator",
    "energy_manager",
)
_SCOPED_ROLES = frozenset({"collector", "sink", "energy_manager"})
_EXPECTED_METHODS = frozenset(
    {
        "GetServiceInfo",
        "GetServiceStatus",
        "GetCapabilities",
        "GetMetrics",
        "GetEvents",
        "Diagnose",
        "GetConfig",
        "ReloadConfig",
        "Watch",
    }
)


def _entry(manifest: dict[str, Any], role: str) -> dict[str, Any]:
    entry = manifest["roles"].get(role)
    assert isinstance(entry, dict), f"BLOCKED: real CommonService role missing: {role}"
    endpoint = entry.get("endpoint")
    assert isinstance(endpoint, str) and endpoint.startswith(("127.0.0.1:", "localhost:"))
    assert isinstance(entry.get("service_id"), str) and entry["service_id"]
    token_env = entry.get("token_env")
    assert isinstance(token_env, str) and token_env.startswith("WIND_HUB_INT_")
    assert (
        entry.get("auth_required") is True
    ), f"BLOCKED: {role} needs explicit real Common RPC authorization contract"
    return entry


def _metadata(entry: dict[str, Any]) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {require_token(entry['token_env'])}"),)


def _reload_metadata(role: str, entry: dict[str, Any]) -> tuple[tuple[str, str], ...]:
    """只允许已授权的重载试验，分权服务不得退回查询身份。"""
    if entry.get("reload_authorized") is not True:
        pytest.fail(f"BLOCKED: {role} has no approved non-mutating ReloadConfig trial")
    if role not in _SCOPED_ROLES:
        return _metadata(entry)
    reference = entry.get("config_token_env")
    if not isinstance(reference, str) or not reference.startswith("WIND_HUB_INT_"):
        pytest.fail(f"BLOCKED: {role} needs an INT config_token_env")
    if reference == entry["token_env"]:
        pytest.fail(f"BLOCKED: {role} needs separate query and config references")
    config = require_token(reference)
    query = require_token(entry["token_env"])
    # 不让 pytest 的断言展开把凭据写入失败日志。
    if hmac.compare_digest(config.encode(), query.encode()):
        pytest.fail(f"BLOCKED: {role} query and config credentials must differ")
    return (("authorization", f"Bearer {config}"),)


def _save(directory: Path, name: str, evidence: dict[str, Any]) -> None:
    (directory / name).write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )


@pytest.mark.parametrize("role", _ROLES)
def test_int11_common_nine_methods_and_watch_first_frame(
    int_manifest: dict[str, Any], int_evidence_dir: Path, role: str
) -> None:
    entry = _entry(int_manifest, role)
    descriptor = common.DESCRIPTOR.services_by_name["CommonService"]
    assert {method.name for method in descriptor.methods} == _EXPECTED_METHODS
    metadata = _metadata(entry)
    with grpc.insecure_channel(entry["endpoint"]) as channel:
        stub = common_rpc.CommonServiceStub(channel)
        info = stub.GetServiceInfo(common.Empty(), metadata=metadata, timeout=15)
        assert info.service_id == entry["service_id"]
        assert info.runtime_instance_id
        status = stub.GetServiceStatus(common.Empty(), metadata=metadata, timeout=15)
        assert status.runtime_state != common.RUNTIME_STATE_UNSPECIFIED
        caps = stub.GetCapabilities(common.Empty(), metadata=metadata, timeout=15)
        metrics = stub.GetMetrics(common.GetMetricsRequest(), metadata=metadata, timeout=15)
        events = stub.GetEvents(common.GetEventsRequest(page_size=5), metadata=metadata, timeout=15)
        diag = stub.Diagnose(
            common.DiagnoseRequest(
                target_id=entry["service_id"],
                timeout_ms=5000,
                correlation_id=str(uuid4()),
            ),
            metadata=metadata,
            timeout=15,
        )
        config = stub.GetConfig(common.Empty(), metadata=metadata, timeout=15)
        assert status.config_hash == config.config_hash
        assert config.config_hash == int_manifest["config_hash"]
        if status.config_hash:
            assert len(status.config_hash) == 64
        stream = stub.Watch(
            common.WatchRequest(topic="service.status"), metadata=metadata, timeout=15
        )
        try:
            first = next(iter(stream))
            assert first.topic == "service.status"
            assert first.sequence > 0
            assert first.runtime_instance_id == info.runtime_instance_id
            assert first.WhichOneof("content") == "data"
            observed = common.GetServiceStatusResponse()
            assert first.data.Unpack(observed)
            assert observed.runtime_state != common.RUNTIME_STATE_UNSPECIFIED
        finally:
            stream.cancel()
        assert all(name for name in caps.rpc_names)
        assert all(metric.name and math.isfinite(metric.value) for metric in metrics.metrics)
        assert all(event.event_id for event in events.events)
        assert diag.overall_status
        reload_metadata = _reload_metadata(role, entry)
        if role in _SCOPED_ROLES:
            with pytest.raises(grpc.RpcError) as denied:
                stub.ReloadConfig(
                    common.ReloadConfigRequest(request_id=str(uuid4())),
                    metadata=metadata,
                    timeout=15,
                )
            assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
        reload_result = stub.ReloadConfig(
            common.ReloadConfigRequest(request_id=str(uuid4())),
            metadata=reload_metadata,
            timeout=20,
        )
        assert reload_result.result in (common.RELOAD_UNCHANGED, common.RELOAD_APPLIED)
        observed_status = stub.GetServiceStatus(common.Empty(), metadata=metadata, timeout=15)
        assert observed_status.config_hash == int_manifest["config_hash"]
    _save(
        int_evidence_dir,
        f"common-{role}.json",
        {
            "run_id": int_manifest["run_id"],
            "role": role,
            "service_id": info.service_id,
            "runtime_instance_id": info.runtime_instance_id,
            "rpc_count": len(_EXPECTED_METHODS),
            "watch_sequence": first.sequence,
            "watch_hash": first.config_hash,
            "query_reload_denied": True if role in _SCOPED_ROLES else None,
            "reload_result": common.ReloadResult.Name(reload_result.result),
            "metrics": len(metrics.metrics),
            "events": len(events.events),
            "diagnostic_status": diag.overall_status,
        },
    )


@pytest.mark.parametrize("role", _ROLES)
def test_int11_common_rejects_unauthorized_config(int_manifest: dict[str, Any], role: str) -> None:
    entry = _entry(int_manifest, role)
    with grpc.insecure_channel(entry["endpoint"]) as channel:
        stub = common_rpc.CommonServiceStub(channel)
        with pytest.raises(grpc.RpcError) as denied:
            stub.ReloadConfig(common.ReloadConfigRequest(request_id=str(uuid4())), timeout=15)
    assert denied.value.code() in (
        grpc.StatusCode.UNAUTHENTICATED,
        grpc.StatusCode.PERMISSION_DENIED,
    ), f"{role} returned the wrong unauthorized error code"


@pytest.mark.parametrize("role", _ROLES)
def test_int11_common_rejects_invalid_watch_topic(int_manifest: dict[str, Any], role: str) -> None:
    entry = _entry(int_manifest, role)
    with grpc.insecure_channel(entry["endpoint"]) as channel:
        stream = common_rpc.CommonServiceStub(channel).Watch(
            common.WatchRequest(topic="not.a.registered.topic"),
            metadata=_metadata(entry),
            timeout=15,
        )
        try:
            with pytest.raises(grpc.RpcError) as denied:
                next(iter(stream))
            assert denied.value.code() == grpc.StatusCode.INVALID_ARGUMENT
        finally:
            stream.cancel()


def test_commander_query_pages_match_cli_without_command_submission(
    int_manifest: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """只使用已签发的 Commander 查询身份，逐页核对 CLI 与直接 RPC。"""
    from typer.testing import CliRunner

    from cli.main import app
    from contracts import commander_pb2 as command
    from contracts import commander_pb2_grpc as command_rpc

    entry = _entry(int_manifest, "commander")
    metadata = _metadata(entry)
    service_id = entry["service_id"]
    target = {
        "endpoint": entry["endpoint"],
        "auth_token_ref": entry["token_env"],
        "rpc_timeout": 10,
    }
    monkeypatch.setenv("WIND_HUB_CLI_SERVICE_TARGETS", json.dumps({service_id: target}))
    with grpc.insecure_channel(entry["endpoint"]) as channel:
        stub = command_rpc.CommanderServiceStub(channel)
        devices: set[str] = set()
        tokens: set[str] = set()
        cursor = ""
        writable = 0
        while True:
            assert cursor not in tokens
            tokens.add(cursor)
            page = stub.ListDevices(
                command.ListDevicesRequest(page_size=1, page_token=cursor),
                metadata=metadata,
                timeout=10,
            )
            assert len(page.devices) == 1
            device = page.devices[0]
            assert device.device_id and device.device_id not in devices
            devices.add(device.device_id)
            actual = stub.GetDevice(
                common.ObjectId(id=device.device_id), metadata=metadata, timeout=10
            )
            assert actual.device == device
            result = CliRunner().invoke(
                app,
                [
                    "call",
                    service_id,
                    "GetDevice",
                    "--request",
                    json.dumps({"id": device.device_id}),
                ],
            )
            assert result.exit_code == 0
            data = json.loads(
                next(line for line in result.output.splitlines() if line.startswith("{"))
            )
            assert data["device"]["device_id"] == device.device_id
            assert data["device"]["revision"] == device.revision
            points: set[str] = set()
            point_tokens: set[str] = set()
            token = ""
            while True:
                assert token not in point_tokens
                point_tokens.add(token)
                subset = stub.ListPoints(
                    command.ListPointsRequest(
                        device_id=device.device_id, page_size=32, page_token=token
                    ),
                    metadata=metadata,
                    timeout=10,
                )
                assert len(subset.points) <= 32
                for point in subset.points:
                    assert point.point_id and point.point_id not in points
                    assert point.revision == device.revision
                    writable += int(point.writable)
                    points.add(point.point_id)
                token = subset.next_page_token
                if not token:
                    break
            assert points
            cursor = page.next_page_token
            if not cursor:
                break
        assert devices and writable > 0
