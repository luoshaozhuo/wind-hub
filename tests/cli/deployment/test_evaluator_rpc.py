"""CLI 通过 Common 身份发现 EE，对端未声明的方法不标为已启用。"""

import json
from concurrent.futures import ThreadPoolExecutor

import grpc
import pytest
from typer.testing import CliRunner

from cli.main import app
from contracts import common_pb2 as common
from contracts import common_pb2_grpc as rpc
from tests.support.rpc_peers import IdentityPeer

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


def test_evaluator_discovery_and_replay_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    from contracts import energy_evaluator_pb2 as ee

    class Evaluation(IdentityPeer):
        def GetServiceInfo(self, request, context):  # noqa: N802
            return common.GetServiceInfoResponse(
                service_id="ee", process_role="energy_evaluator", contract_version="1"
            )

        def GetCapabilities(self, request, context):  # noqa: N802
            return common.GetCapabilitiesResponse(rpc_names=["GetOperation"])

    requests = []

    def lookup(request, context):
        requests.append(request)
        return ee.Operation(key=ee.OperationKey(farm_id="farm", operation_id="b"), state="running")

    with ThreadPoolExecutor(max_workers=2) as workers:
        server = grpc.server(workers)
        rpc.add_CommonServiceServicer_to_server(Evaluation(), server)
        server.add_generic_rpc_handlers(
            (
                grpc.method_handlers_generic_handler(
                    "windhub.energy_evaluator.v1.EnergyEvaluatorService",
                    {
                        "GetOperation": grpc.unary_unary_rpc_method_handler(
                            lookup,
                            request_deserializer=ee.OperationKey.FromString,
                            response_serializer=ee.Operation.SerializeToString,
                        )
                    },
                ),
            )
        )
        port = server.add_insecure_port("127.0.0.1:0")
        monkeypatch.setenv("EE_TEST_TOKEN", "e" * 40)
        monkeypatch.setenv(
            "WIND_HUB_CLI_SERVICE_TARGETS",
            json.dumps(
                {
                    "ee": {
                        "auth_token_ref": "EE_TEST_TOKEN",
                        "endpoint": f"127.0.0.1:{port}",
                        "rpc_timeout": 3,
                    }
                }
            ),
        )
        server.start()
        try:
            runner = CliRunner()
            result = runner.invoke(app, ["interfaces", "ee"])
            assert result.exit_code == 0, result.output
            methods = json.loads(result.stdout)["methods"]
            assert len(methods) == 19
            assert [m["method"] for m in methods if m["advertised"]] == [
                "windhub.energy_evaluator.v1.EnergyEvaluatorService/GetOperation"
            ]
            result = runner.invoke(
                app,
                [
                    "call",
                    "ee",
                    "GetOperation",
                    "--request",
                    '{"farmId":"farm","operationId":"original"}',
                ],
            )
            assert result.exit_code == 0, result.output
            assert json.loads(result.stdout)["key"]["operation_id"] == "b"
            assert requests == [ee.OperationKey(farm_id="farm", operation_id="original")]
        finally:
            server.stop(0).wait()
