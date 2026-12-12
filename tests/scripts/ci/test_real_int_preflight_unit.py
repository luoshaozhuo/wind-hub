"""Unit checks for real INT admission; no live services or forged E2E verdicts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from tests.collector.configuration.test_wide_row_limits import _reliable_config
from tests.cross_module import real_plc_contract
from tests.cross_module.test_xmod_fault_recovery_real import _storage_time_tolerance
from tests.cross_module.test_xmod_tc_001_003_real import _find_persisted_source_match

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
    monkeypatch.setattr(
        Stub, "GetServiceRuntimeConfig", Stub.get_service_runtime_config, raising=False
    )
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


def _history_sample(at: datetime, value: float = 12.0) -> dict[str, Any]:
    return {
        "device_id": "device-1",
        "point_id": "p1",
        "time": at,
        "quality": "GOOD",
        "value": value,
    }


def test_history_main_match_requires_same_source_sample_at_both_physical_outlets() -> None:
    at = datetime.now(UTC)
    dg_truth = [_history_sample(at)]
    collector = [
        {**_history_sample(at), "sample_id": "s1", "batch_id": "b1"},
        {**_history_sample(at + timedelta(seconds=3), 14), "sample_id": "s2", "batch_id": "b2"},
    ]
    rpc = [_history_sample(at), _history_sample(at + timedelta(seconds=3), 14)]
    sql = [_history_sample(at)]
    result = _find_persisted_source_match(
        dg_truth,
        collector,
        rpc,
        sql,
        source_seconds=1,
        storage_seconds=1,
        relative=0.005,
    )
    assert result is not None
    assert result["sample"]["sample_id"] == "s1"
    assert result["storage_rpc"]["matched"] == 1
    assert result["tdengine"]["matched"] == 1


def test_history_main_does_not_combine_different_persisted_samples() -> None:
    at = datetime.now(UTC)
    truth = [_history_sample(at), _history_sample(at + timedelta(seconds=3), 14)]
    collector = [
        {**_history_sample(at), "sample_id": "s1", "batch_id": "b1"},
        {**_history_sample(at + timedelta(seconds=3), 14), "sample_id": "s2", "batch_id": "b2"},
    ]
    result = _find_persisted_source_match(
        truth,
        collector,
        [_history_sample(at)],
        [_history_sample(at + timedelta(seconds=3), 14)],
        source_seconds=1,
        storage_seconds=1,
        relative=0.005,
    )
    assert result is None


def test_history_main_rejects_jetstream_sample_without_dg_truth() -> None:
    at = datetime.now(UTC)
    result = _find_persisted_source_match(
        [_history_sample(at, 12)],
        [{**_history_sample(at, 60), "sample_id": "s1", "batch_id": "b1"}],
        [_history_sample(at, 60)],
        [_history_sample(at, 60)],
        source_seconds=1,
        storage_seconds=1,
        relative=0.005,
    )
    assert result is None


def test_history_main_rejects_duplicate_physical_rows() -> None:
    at = datetime.now(UTC)
    truth = [_history_sample(at)]
    collector = [{**_history_sample(at), "sample_id": "s1", "batch_id": "b1"}]
    duplicate_rpc = [_history_sample(at), _history_sample(at)]
    assert (
        _find_persisted_source_match(
            truth,
            collector,
            duplicate_rpc,
            [_history_sample(at)],
            source_seconds=1,
            storage_seconds=1,
            relative=0.005,
        )
        is None
    )
    assert (
        _find_persisted_source_match(
            truth,
            collector,
            [_history_sample(at)],
            duplicate_rpc,
            source_seconds=1,
            storage_seconds=1,
            relative=0.005,
        )
        is None
    )
