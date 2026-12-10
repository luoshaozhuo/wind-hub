"""Unit checks for real INT admission; no live services or forged E2E verdicts."""

from __future__ import annotations

from typing import Any

import pytest

from tests.collector.configuration.test_wide_row_limits import _reliable_config
from tests.cross_module import real_plc_contract
from tests.cross_module.test_xmod_fault_recovery_real import _storage_time_tolerance

pytestmark = [pytest.mark.unit, pytest.mark.functional, pytest.mark.mock_service]


def _inputs() -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = {
        "config_hash": "a" * 64,
        "roles": {
            "configuration": {
                "endpoint": "127.0.0.1:50051",
                "token_env": "WIND_HUB_INT_CONFIGURATION_TOKEN",
            },
            "collector": {"service_id": "collector-reliable"},
        },
    }
    segment = {
        "source_device_id": "device-1",
        "protocol": "modbus",
        "nats": {"subject": "wh.hist.batch.farm-a.collector-reliable.device-1"},
    }
    return manifest, segment


def _configure_stub(monkeypatch: pytest.MonkeyPatch, response: Any) -> None:
    class Channel:
        def __enter__(self) -> Channel:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class Stub:
        def __init__(self, _channel: object) -> None:
            pass

        def get_service_runtime_config(self, request: Any, **kwargs: Any) -> Any:
            assert request.service_id == "collector-reliable"
            assert request.service_type == real_plc_contract.cfg.SERVICE_COLLECTOR
            assert kwargs["timeout"] == 15
            return response

    monkeypatch.setenv("WIND_HUB_INT_CONFIGURATION_TOKEN", "x" * 32)
    monkeypatch.setattr(real_plc_contract.grpc, "insecure_channel", lambda _endpoint: Channel())
    monkeypatch.setattr(Stub, "GetServiceRuntimeConfig", Stub.get_service_runtime_config, raising=False)
    monkeypatch.setattr(real_plc_contract.cfg_rpc, "ConfigurationServiceStub", Stub)


def test_history_preflight_accepts_signed_reliable_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    response = _reliable_config(points=2)
    _configure_stub(monkeypatch, response)
    manifest, segment = _inputs()
    assert real_plc_contract.verify_reliable_collector(manifest, segment) == "a" * 64


@pytest.mark.parametrize(
    "failure", ["realtime", "missing_device", "disabled_task", "wrong_subject", "stale_hash"]
)
def test_history_preflight_rejects_false_claims(
    monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    response = _reliable_config(points=2)
    manifest, segment = _inputs()
    if failure == "realtime":
        delivery = next(
            field
            for field in response.collector.service_parameters.fields
            if field.column == "delivery_mode"
        )
        delivery.value.string_value = "realtime"
    elif failure == "missing_device":
        response.collector.devices[0].device_id = "different-device"
    elif failure == "disabled_task":
        response.collector.tasks[0].effective_enabled = False
    elif failure == "wrong_subject":
        segment["nats"]["subject"] = "wh.hist.batch.farm-a.collector-realtime.device-1"
    elif failure == "stale_hash":
        response.config_hash = "f" * 64
    _configure_stub(monkeypatch, response)
    with pytest.raises(AssertionError, match="BLOCKED:"):
        real_plc_contract.verify_reliable_collector(manifest, segment)


@pytest.mark.parametrize("seconds", [0, 0.25, 1.0])
def test_physical_storage_tolerance_accepts_strict_values(seconds: float) -> None:
    assert _storage_time_tolerance({"storage_time_tolerance_seconds": seconds}) == seconds


@pytest.mark.parametrize("seconds", [-0.1, 1.00001, 3.0])
def test_physical_storage_tolerance_rejects_relaxation(seconds: float) -> None:
    with pytest.raises(ValueError, match="<= 1 second"):
        _storage_time_tolerance({"storage_time_tolerance_seconds": seconds})


def test_physical_storage_tolerance_defaults_to_one_second() -> None:
    assert _storage_time_tolerance({"tolerance": {"seconds": 3}}) == 1.0
