"""通过真实 gRPC 通道检查业务启动配置的权威 Hash 边界。"""

import grpc
import pytest

from contracts import configuration_pb2 as pb
from contracts import configuration_pb2_grpc as rpc
from core.infrastructure.runtime_config import RuntimeBootstrap, get_runtime_config
from tests.support.rpc_peers import RuntimeConfigurationPeer

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


@pytest.mark.asyncio
async def test_configuration_hash_is_authoritative() -> None:
    response = pb.ServiceRuntimeConfigResponse(
        service_id="collector-a", service_type=pb.SERVICE_COLLECTOR
    )
    response.collector.service.service_id = response.service_id

    class Configuration(RuntimeConfigurationPeer):
        async def GetServiceRuntimeConfig(self, request, context):  # noqa: N802
            assert request.service_id == response.service_id
            return response

    server = grpc.aio.server()
    rpc.add_ConfigurationServiceServicer_to_server(Configuration(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    bootstrap = RuntimeBootstrap(response.service_id, f"127.0.0.1:{port}")
    await server.start()
    try:
        for invalid in ("", "a" * 63, "b" * 65, "A" * 64, "z" * 64, "a" * 63 + " "):
            response.config_hash = invalid
            with pytest.raises(ValueError, match="invalid service configuration hash"):
                await get_runtime_config(bootstrap, response.service_type)
        for valid in ("ab" * 32, "ca" * 32):
            response.config_hash = valid
            loaded = await get_runtime_config(bootstrap, response.service_type)
            assert loaded.config_hash == valid and loaded.config == response
    finally:
        await server.stop(0)


@pytest.mark.parametrize("role", ["collector", "commander", "sink", "gateway", "generator"])
@pytest.mark.asyncio
async def test_bootstrap_rejects_alias_and_does_not_fallback_on_dns_failure(
    monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    kinds = {
        "collector": pb.SERVICE_COLLECTOR,
        "commander": pb.SERVICE_COMMANDER,
        "sink": pb.SERVICE_SINK,
        "gateway": pb.SERVICE_GATEWAY,
        "generator": pb.SERVICE_DATA_GENERATOR,
    }
    monkeypatch.setenv("SERVICE_ID", role)
    for host in ("127.0.0.1", "configuration.invalid", "localhost"):
        monkeypatch.setenv("CONFIGURATION_ENDPOINT", f"{host}:50051")
        with pytest.raises(ValueError, match="configuration:<port>"):
            RuntimeBootstrap.from_environment()
    monkeypatch.setenv("CONFIGURATION_ENDPOINT", "configuration:50051")
    attempted = []

    def unavailable(endpoint, **options):
        attempted.append(endpoint)
        raise OSError("DNS unavailable")

    monkeypatch.setattr(grpc.aio, "insecure_channel", unavailable)
    with pytest.raises(OSError, match="DNS unavailable"):
        await get_runtime_config(RuntimeBootstrap.from_environment(), kinds[role])
    assert attempted == ["configuration:50051"]


@pytest.mark.asyncio
async def test_evaluator_binding_checks_flat_identity_options_and_configuration_hash() -> None:
    from asyncio import to_thread

    from deployment.infrastructure.configuration_client import verify_runtime_configuration

    response = pb.ServiceRuntimeConfigResponse(
        service_id="ee-01", service_type=pb.SERVICE_ENERGY_EVALUATOR, config_hash="a" * 64
    )
    ee = response.energy_evaluator
    ee.service_id = response.service_id
    ee.farm_id = "f1"
    ee.bind_host = "0.0.0.0"
    ee.port = 50090
    ee.options.queue_limit = 16
    ee.options.storage_id = "storage-main"
    ee.options.result_path = "/var/lib/windhub/ee/result.sqlite3"
    environment = {
        f"WIND_HUB_ENERGY_EVALUATOR_{role}_TOKEN": f"test-{role}".ljust(40, "x")
        for role in ("QUERY", "CONFIG", "TASK", "DELETE")
    }
    environment["WIND_HUB_DEPLOYMENT_DOMAIN"] = "test"
    environment["WIND_HUB_STORAGE_EE_TOKEN"] = "s" * 40
    environment["WIND_HUB_ENERGY_EVALUATOR_REPLAY_TOKEN"] = "r" * 40
    service = {
        "environment": environment,
        "volumes": [{"type": "volume", "source": "test-ee", "target": "/var/lib/windhub/ee"}],
    }
    response.policies.add(id="policy-1", farm_id="f1").alarm_spec.low = 0

    class Configuration(RuntimeConfigurationPeer):
        async def GetDatabaseInfo(self, request, context):  # noqa: N802
            return pb.DatabaseInfo(ready=True, config_hash="a" * 64)

        async def GetServiceRuntimeConfig(self, request, context):  # noqa: N802
            assert request.service_type == pb.SERVICE_ENERGY_EVALUATOR
            assert request.service_id == response.service_id
            return response

    server = grpc.aio.server()
    rpc.add_ConfigurationServiceServicer_to_server(Configuration(), server)
    endpoint = f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
    bootstrap = RuntimeBootstrap(response.service_id, endpoint)

    async def preflight():
        return await to_thread(
            verify_runtime_configuration,
            endpoint,
            [("ee-01", "energy-evaluator")],
            {"energy-evaluator": service},
            {},
        )

    await server.start()
    try:
        result = await get_runtime_config(bootstrap, response.service_type)
        assert result.config == response
        assert result.config.policies[0].alarm_spec.HasField("low")
        assert await preflight() == response.config_hash
        response.config_hash = "b" * 64
        with pytest.raises(ValueError, match="hash changed"):
            await preflight()
        response.config_hash = "a" * 64
        for field in ("service_id", "farm_id", "options"):
            saved = pb.ServiceRuntimeConfigResponse()
            saved.CopyFrom(response)
            response.energy_evaluator.ClearField(field)
            with pytest.raises(ValueError, match="EnergyEvaluator"):
                await get_runtime_config(bootstrap, response.service_type)
            with pytest.raises(ValueError, match="EnergyEvaluator"):
                await preflight()
            response.CopyFrom(saved)
    finally:
        await server.stop(0)
