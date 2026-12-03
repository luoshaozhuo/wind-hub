"""Strict token-only Gateway Service configuration admission.

D10 收敛后配置由 Configuration SQLite DTO 装配为 pydantic 模型
（industrial_gateway.infrastructure.config.schema），不再存在 YAML 候选
准入。本测试对现行模型保持同样的严格准入契约。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from pydantic import ValidationError

from industrial_gateway.infrastructure.config.schema import (
    ControlTarget,
    GrpcConfig,
    SecurityCaller,
    SecurityConfig,
    ServerConfig,
    ServerControl,
    SimulationTarget,
)

pytestmark = pytest.mark.module


def _caller(index: int = 0) -> dict[str, Any]:
    return {
        "caller_id": f"caller-{index}",
        "token_env": f"GATEWAY_TOKEN_{index}",
        "permissions": ["read"],
    }


def test_valid_security_and_grpc_admission() -> None:
    security = SecurityConfig(callers=[_caller(0), _caller(1)])
    assert security.callers[0].token_env == "GATEWAY_TOKEN_0"
    grpc_config = GrpcConfig(listen_host="127.0.0.1", listen_port=50073)
    assert grpc_config.sink_listener_port is None


@pytest.mark.parametrize(
    "mutator",
    [
        lambda doc: doc.update({"permissions_extra": {"operator": ["read"]}}),
        lambda doc: doc.update({"tls": {"enabled": False}}),
        lambda doc: doc.update({"listen_host": "192.168.10.5"}),
    ],
)
def test_grpc_rejects_unknown_fields_and_unknown_interface(
    mutator: Callable[[dict[str, Any]], object],
) -> None:
    doc: dict[str, Any] = {"listen_host": "127.0.0.1", "listen_port": 50073}
    mutator(doc)
    with pytest.raises(ValidationError):
        GrpcConfig.model_validate(doc)


def test_security_callers_must_not_be_empty() -> None:
    with pytest.raises(ValidationError):
        SecurityConfig.model_validate({"callers": []})


@pytest.mark.parametrize(
    "mutator",
    [
        lambda doc: doc.pop("token_env"),
        lambda doc: doc.update({"token_env": "env:BAD"}),
        lambda doc: doc.update({"permissions": ["admin"]}),
        lambda doc: doc.update({"permissions": []}),
    ],
)
def test_security_caller_rejects_invalid_identity(
    mutator: Callable[[dict[str, Any]], object],
) -> None:
    doc = _caller(0)
    mutator(doc)
    with pytest.raises(ValidationError):
        SecurityCaller.model_validate(doc)


def test_sink_listener_requires_distinct_port() -> None:
    with pytest.raises(ValidationError, match="listener"):
        GrpcConfig.model_validate(
            {"listen_host": "127.0.0.1", "listen_port": 50073, "sink_listener_port": 50073}
        )


def test_duplicate_caller_token_reference_is_rejected() -> None:
    first, second = _caller(0), _caller(1)
    second["token_env"] = first["token_env"]
    with pytest.raises(ValidationError, match="duplicate"):
        SecurityConfig.model_validate({"callers": [first, second]})


@pytest.mark.parametrize("bad", [0, -1, True, False, 5000.0, "5000", None])
def test_read_stale_after_ms_rejects_invalid_values(bad: object) -> None:
    """零、负数、布尔、非整数期限必须被配置校验拒绝；None 表示未配置。"""
    server = {
        "server_id": "gateway-1",
        "device_id": "dev-1",
        "listen_host": "127.0.0.1",
        "listen_port": 502,
        "read_stale_after_ms": bad,
        "control": {"enabled": False, "target": {"kind": "none"}},
    }
    if bad is None:
        config = ServerConfig.model_validate(server)
        assert config.read_stale_after_ms is None
    else:
        with pytest.raises(ValidationError):
            ServerConfig.model_validate(server)


def test_control_target_requires_token_identity() -> None:
    with pytest.raises(ValidationError):
        ControlTarget.model_validate({"kind": "commander", "endpoint": "commander:50051"})
    with pytest.raises(ValidationError):
        ControlTarget.model_validate({"kind": "none", "token_env": "EXTRA_TOKEN"})
    with pytest.raises(ValidationError):
        SimulationTarget.model_validate(
            {"endpoint": "data-generator:50051", "token_env": "GEN_TOKEN", "scenario_id": " "}
        )


def test_disabled_control_rejects_active_mappings() -> None:
    with pytest.raises(ValidationError):
        ServerControl.model_validate(
            {
                "enabled": False,
                "target": {"kind": "none"},
                "mappings": [{"variable_id": "v1", "target_point_id": "p1"}],
            }
        )
    with pytest.raises(ValidationError):
        ServerControl.model_validate(
            {
                "enabled": True,
                "target": {"kind": "none"},
                "mappings": [{"variable_id": "v1", "target_point_id": "p1"}],
            }
        )
