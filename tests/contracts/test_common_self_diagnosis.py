"""Service-ID self diagnosis is aggregate; named device/delivery targets stay strict."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from contracts import common_pb2 as common
from collector.infrastructure.adapters.inbound.grpc.service import CollectorCommonService
from data_generator.infrastructure.adapters.inbound.service import GeneratorCommonService
from industrial_gateway.infrastructure.adapters.inbound.grpc import service as gateway_rpc
from sink_service.infrastructure.service import SinkCommonService

pytestmark = [pytest.mark.unit, pytest.mark.functional]


class _Context:
    async def abort(self, _code: Any, message: str) -> None:
        raise ValueError(message)


@pytest.mark.asyncio
async def test_collector_self_diagnosis_observes_broker_without_device_lookup() -> None:
    service = object.__new__(CollectorCommonService)
    service._service_id = "collector-realtime"
    service._acquisition = SimpleNamespace(workers={})
    service._publisher = SimpleNamespace(connected=True)
    result = await service.Diagnose(
        common.DiagnoseRequest(target_id="collector-realtime", timeout_ms=5000),
        _Context(),
    )
    assert {stage.stage for stage in result.stages} == {"NATS_CONNECTION", "NATS_PUBLISH"}
    assert next(stage for stage in result.stages if stage.stage == "NATS_CONNECTION").status == "PASS"
    with pytest.raises(ValueError, match="unknown diagnostic device"):
        await service.Diagnose(common.DiagnoseRequest(target_id="not-a-device"), _Context())


@pytest.mark.asyncio
async def test_sink_self_diagnosis_uses_aggregate_scope() -> None:
    service = object.__new__(SinkCommonService)
    service._identity = SimpleNamespace(service_id="sink-main")
    selected: list[str] = []

    async def diagnose(target: str) -> dict[str, dict[str, str]]:
        selected.append(target)
        return {"nats": {"status": "PASS", "detail": "connected"}}

    service._runtime = SimpleNamespace(
        plan=SimpleNamespace(deliveries=()),
        diagnose=diagnose,
    )
    result = await service.Diagnose(
        common.DiagnoseRequest(target_id="sink-main"), _Context()
    )
    assert result.overall_status == "PASS"
    assert selected == [""]
    with pytest.raises(ValueError, match="unknown Sink Delivery"):
        await service.Diagnose(common.DiagnoseRequest(target_id="unknown"), _Context())


@pytest.mark.asyncio
async def test_generator_self_diagnosis_does_not_require_generation_id() -> None:
    service = object.__new__(GeneratorCommonService)
    service._identity = SimpleNamespace(service_id="generator-main")
    service._runtime = SimpleNamespace(generations={})
    result = await service.Diagnose(
        common.DiagnoseRequest(target_id="generator-main"), _Context()
    )
    assert result.overall_status
    with pytest.raises(ValueError, match="unknown Generator generation"):
        await service.Diagnose(common.DiagnoseRequest(target_id="unknown"), _Context())


@pytest.mark.asyncio
async def test_gateway_self_diagnosis_expands_scope_without_changing_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = object.__new__(gateway_rpc.GatewayCommonService)
    service._identity = SimpleNamespace(service_id="gateway-g2")
    service._runtime = SimpleNamespace()
    observed: list[str] = []

    async def authorize(*_args: object) -> None:
        return None

    async def diagnose(request: common.DiagnoseRequest) -> common.DiagnoseResponse:
        observed.append(request.target_id)
        return common.DiagnoseResponse(overall_status="UNKNOWN")

    service._diagnostics = SimpleNamespace(diagnose=diagnose)
    monkeypatch.setattr(gateway_rpc, "_authorize", authorize)
    original = common.DiagnoseRequest(target_id="gateway-g2")
    result = await service.Diagnose(original, _Context())
    assert result.overall_status == "UNKNOWN"
    assert original.target_id == "gateway-g2"
    assert observed == [""]
