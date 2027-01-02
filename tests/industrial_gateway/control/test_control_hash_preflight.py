"""Control E2E preflight must reject stale live service configurations."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import grpc
import pytest
from google.protobuf.any_pb2 import Any as ProtobufAny

from contracts import commander_pb2_grpc as commander_rpc
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as config_pb
from tests.e2e import test_dcems_control

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]

_HASH = "a" * 64
_STALE = "b" * 64


class Channel:
    def __init__(self, endpoint: str) -> None:
        self.endpoint = endpoint

    def __enter__(self) -> Channel:
        return self

    def __exit__(self, *_args: Any) -> None:
        return None


def _install(
    monkeypatch: pytest.MonkeyPatch,
    responses: dict[str, str],
) -> None:
    monkeypatch.setenv("WIND_HUB_INT_G1_TOKEN", "g" * 40)
    monkeypatch.setenv("WIND_HUB_INT_COMMANDER_TOKEN", "c" * 40)
    monkeypatch.setattr(grpc, "insecure_channel", Channel)

    class CommonStub:
        def __init__(self, channel: Channel) -> None:
            self.endpoint = channel.endpoint

        def GetConfig(self, *_args: Any, **_kwargs: Any) -> SimpleNamespace:  # noqa: N802
            return SimpleNamespace(config_hash=responses[self.endpoint])

    monkeypatch.setattr(common_rpc, "CommonServiceStub", CommonStub)


def _roles() -> tuple[dict[str, str], dict[str, str]]:
    return (
        {"endpoint": "127.0.0.1:50073", "token_env": "WIND_HUB_INT_G1_TOKEN"},
        {"endpoint": "127.0.0.1:50052", "token_env": "WIND_HUB_INT_COMMANDER_TOKEN"},
    )


def test_both_services_must_match_signed_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install(
        monkeypatch,
        {"127.0.0.1:50073": _HASH, "127.0.0.1:50052": _HASH},
    )
    test_dcems_control._require_active_control_hash(_HASH, *_roles())


@pytest.mark.parametrize("stale_role", ("127.0.0.1:50073", "127.0.0.1:50052"))
def test_stale_gateway_or_commander_blocks_control(
    monkeypatch: pytest.MonkeyPatch, stale_role: str
) -> None:
    observations = {"127.0.0.1:50073": _HASH, "127.0.0.1:50052": _HASH}
    observations[stale_role] = _STALE
    _install(monkeypatch, observations)
    with pytest.raises(AssertionError, match="active config_hash differs"):
        test_dcems_control._require_active_control_hash(_HASH, *_roles())


def test_request_result_uses_original_gateway_caller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CLI 可查询服务，但不能冒充 Gateway 查询其隔离的 request_id。"""
    monkeypatch.setenv("WIND_HUB_INT_GATEWAY_QUERY", "g" * 40)
    monkeypatch.setenv("WIND_HUB_INT_COMMANDER_CLI", "c" * 40)
    monkeypatch.setattr(grpc, "insecure_channel", Channel)
    seen: list[tuple[tuple[str, str], ...]] = []

    class CommanderStub:
        def __init__(self, _channel: Channel) -> None:
            pass

        def GetRequestResult(self, _request: Any, **kwargs: Any) -> SimpleNamespace:  # noqa: N802
            seen.append(kwargs["metadata"])
            return SimpleNamespace(state="SUCCEEDED", request_id="g1-original-request")

    monkeypatch.setattr(commander_rpc, "CommanderServiceStub", CommanderStub)
    returned = test_dcems_control._settled(
        {
            "endpoint": "127.0.0.1:53052",
            "token_env": "WIND_HUB_INT_COMMANDER_CLI",
            "gateway_query_token_env": "WIND_HUB_INT_GATEWAY_QUERY",
        },
        "g1-original-request",
    )
    assert returned.state == "SUCCEEDED"
    assert seen == [(("authorization", f"Bearer {'g' * 40}"),)]


@pytest.mark.parametrize("availability", ("BLOCKED", "DISABLED", "CONFIGURED"))
def test_gateway_caller_preflight_pins_active_commander_revision(
    availability: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WIND_HUB_INT_GATEWAY_QUERY", "g" * 40)
    monkeypatch.setenv("WIND_HUB_INT_COMMANDER_CLI", "c" * 40)
    monkeypatch.setattr(grpc, "insecure_channel", Channel)
    dto = config_pb.CommanderRuntimeConfig()
    dto.service.port = 53052
    payload = ProtobufAny()
    payload.Pack(dto)

    class CommonStub:
        def __init__(self, _channel: Channel) -> None:
            pass

        def GetConfig(self, *_args: Any, **kwargs: Any) -> SimpleNamespace:  # noqa: N802
            assert kwargs["metadata"] == (("authorization", f"Bearer {'g' * 40}"),)
            return SimpleNamespace(applied_config=payload, config_hash=_HASH)

    class CommanderStub:
        def __init__(self, _channel: Channel) -> None:
            pass

        def GetDevice(self, *_args: Any, **kwargs: Any) -> SimpleNamespace:  # noqa: N802
            assert kwargs["metadata"] == (("authorization", f"Bearer {'g' * 40}"),)
            return SimpleNamespace(
                device=SimpleNamespace(
                    device_id="WTG_SIM01", revision=_HASH, availability=availability
                )
            )

    monkeypatch.setattr(common_rpc, "CommonServiceStub", CommonStub)
    monkeypatch.setattr(commander_rpc, "CommanderServiceStub", CommanderStub)

    def query() -> int:
        return test_dcems_control._require_commander_gateway_query(
            {
                "endpoint": "127.0.0.1:53052",
                "token_env": "WIND_HUB_INT_COMMANDER_CLI",
                "gateway_query_token_env": "WIND_HUB_INT_GATEWAY_QUERY",
            },
            "WTG_SIM01",
            _HASH,
        )

    if availability != "CONFIGURED":
        with pytest.raises(AssertionError, match=f"availability={availability}"):
            query()
        return
    port = query()
    assert port == 53052


@pytest.mark.parametrize("wrong", ("gateway", "commander"))
def test_mismatched_live_control_token_pair_is_rejected(
    monkeypatch: pytest.MonkeyPatch, wrong: str
) -> None:
    monkeypatch.setenv("WIND_HUB_INT_GATEWAY_QUERY", "g" * 40)

    def inspect(container: str, _project: str) -> dict[str, Any]:
        if container == "g1":
            value = "a" * 40 if wrong == "gateway" else "g" * 40
            return {"Config": {"Env": ["WIND_HUB_COMMANDER_GATEWAY_TOKEN=" + value]}}
        value = "b" * 40 if wrong == "commander" else "g" * 40
        return {"Config": {"Env": ["WIND_HUB_COMMANDER_GATEWAY_TOKEN=" + value]}}

    monkeypatch.setattr(test_dcems_control, "docker_inspect", inspect)
    with pytest.raises(AssertionError, match="tokens differ"):
        test_dcems_control._require_control_token_pair(
            {"container": "g1"},
            {"container": "commander"},
            "windhub-int-business-fixture",
            "WIND_HUB_INT_GATEWAY_QUERY",
        )
