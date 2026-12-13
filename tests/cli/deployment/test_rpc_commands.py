"""使用隔离回环 gRPC 对端证明 CLI 的身份与单次调用边界。"""

import json
import threading
from concurrent.futures import ThreadPoolExecutor

import grpc
import pytest
from typer.testing import CliRunner

from cli.main import _run_shell_command, app
from cli.rpc_commands import _select
from contracts import collector_pb2, commander_pb2, commander_pb2_grpc, common_pb2, common_pb2_grpc

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]
TOKEN = "cli-test-" + "x" * 32


class _Peer(common_pb2_grpc.CommonServiceServicer, commander_pb2_grpc.CommanderServiceServicer):
    def __init__(self):
        self.closed = threading.Event()
        self.calls = []
        self.identity = "cmd"
        self.version = "1"

    def GetServiceInfo(self, request, context):  # noqa: N802
        if dict(context.invocation_metadata()).get("authorization") != f"Bearer {TOKEN}":
            context.abort(grpc.StatusCode.UNAUTHENTICATED, TOKEN)
        return common_pb2.GetServiceInfoResponse(
            service_id=self.identity, process_role="commander", contract_version=self.version
        )

    def GetCapabilities(self, request, context):  # noqa: N802
        return common_pb2.GetCapabilitiesResponse(
            rpc_names=["SubmitCommands", "Watch", "GetCapabilities"]
        )

    def SubmitCommands(self, request, context):  # noqa: N802
        self.calls.append(request)
        if request.request_id == "lost":
            context.abort(grpc.StatusCode.UNAVAILABLE, TOKEN)
        return commander_pb2.SubmitCommandsResponse(
            request_id=request.request_id, accepted=True, state="ACCEPTED", message=TOKEN
        )

    def Watch(self, request, context):  # noqa: N802
        if request.topic == "cancel":
            context.add_callback(self.closed.set)
            yield common_pb2.WatchFrame(topic=request.topic, sequence=1)
            self.closed.wait(5)
            return
        yield common_pb2.WatchFrame(topic=request.topic, sequence=1)
        yield common_pb2.WatchFrame(
            topic=request.topic, sequence=4, gap=common_pb2.WatchGap(lost_count=2, count_known=True)
        )


@pytest.fixture
def peer(monkeypatch):
    target = _Peer()
    with ThreadPoolExecutor(max_workers=3) as executor:
        server = grpc.server(executor)
        common_pb2_grpc.add_CommonServiceServicer_to_server(target, server)
        commander_pb2_grpc.add_CommanderServiceServicer_to_server(target, server)
        port = server.add_insecure_port("127.0.0.1:0")
        monkeypatch.setenv("CLI_TEST_TOKEN", TOKEN)
        monkeypatch.setenv(
            "WIND_HUB_CLI_SERVICE_TARGETS",
            json.dumps(
                {
                    "cmd": {
                        "auth_token_ref": "CLI_TEST_TOKEN",
                        "endpoint": f"127.0.0.1:{port}",
                        "rpc_timeout": 3,
                    }
                }
            ),
        )
        server.start()
        try:
            yield target
        finally:
            server.stop(0).wait(timeout=4)


def _invoke(*args, code=0):
    result = CliRunner().invoke(app, list(args))
    assert result.exit_code == code, (result.output, result.exception)
    assert TOKEN not in result.output
    return [json.loads(line) for line in result.output.splitlines() if line.startswith("{")]


def test_interfaces(peer):
    (catalog,) = _invoke("interfaces", "cmd", "SubmitCommands")
    assert (
        catalog["source"] == "LOCAL_CONTRACT" and catalog["reflection"] == "DISCOVERY_UNAVAILABLE"
    )
    (method,) = catalog["methods"]
    assert method["advertised"] and method["function"] == "NOT_DOCUMENTED"
    assert method["input"]["type"].endswith(".SubmitCommandsRequest")
    assert not peer.calls
    matching = [
        service.methods_by_name["ListDevices"]
        for module in (collector_pb2, commander_pb2)
        for service in module.DESCRIPTOR.services_by_name.values()
    ]
    with pytest.raises(ValueError, match="AMBIGUOUS_METHOD"):
        _select(matching, "ListDevices")
    assert _select(matching, "windhub.commander.v1.CommanderService/ListDevices") == matching[1]


def test_submit_once(peer, tmp_path):
    path = tmp_path / "request.json"
    path.write_text(
        '{"requestId":"first","commands":[{"deviceId":"d","pointId":"p","value":{"doubleValue":2}}]}',
        encoding="utf-8",
    )
    (reply,) = _invoke("call", "cmd", "SubmitCommands", "--request-file", str(path))
    assert reply["accepted"] and reply["state"] == "ACCEPTED"
    assert peer.calls[0].commands[0].value.double_value == 2
    _invoke("call", "cmd", "SubmitCommands", "--request", '{"requestId":"lost"}', code=3)
    _invoke(
        "call",
        "cmd",
        "SubmitCommands",
        "--request",
        '{"commands":[{"value":{"doubleValue":1,"boolValue":true}}]}',
        code=2,
    )
    _invoke("call", "cmd", "Watch", "--request", '{"filter":{"@type":"invalid/unknown"}}', code=2)
    assert [item.request_id for item in peer.calls] == ["first", "lost"]


def test_common_call(peer, monkeypatch):
    (reply,) = _invoke("call", "cmd", "windhub.common.v1.CommonService/GetCapabilities")
    assert "SubmitCommands" in reply["rpc_names"]
    peer.version = "2"
    _invoke("call", "cmd", "SubmitCommands", code=2)
    peer.version = "1"
    peer.identity = "other"
    _invoke("call", "cmd", "SubmitCommands", code=2)
    monkeypatch.setenv("CLI_TEST_TOKEN", "y" * 40)
    _invoke("call", "cmd", "SubmitCommands", code=2)
    assert not peer.calls


def test_watch_gap(peer):
    frames = _invoke("call", "cmd", "Watch", "--request", '{"topic":"service.status"}')
    assert [frame["sequence"] for frame in frames] == ["1", "4"]
    assert frames[1]["gap"]["lost_count"] == "2" and frames[1]["gap"]["count_known"]
    assert not peer.calls


def test_shell_and_single_call_share_authorization_and_request(peer, monkeypatch, capsys):
    request = '{"requestId":"same"}'
    command = f"call cmd SubmitCommands --request '{request}'"
    _invoke("call", "cmd", "SubmitCommands", "--request", request)
    assert _run_shell_command(command)
    assert len(peer.calls) == 2 and peer.calls[0] == peer.calls[1]
    monkeypatch.setenv("CLI_TEST_TOKEN", "z" * 40)
    _invoke("call", "cmd", "SubmitCommands", "--request", request, code=2)
    assert _run_shell_command(command)
    captured = capsys.readouterr()
    assert "status 2" in captured.err
    assert TOKEN not in captured.out + captured.err
    assert len(peer.calls) == 2


def test_keyboard_interrupt_cancels_watch_at_peer(peer, monkeypatch):
    def interrupt(message, options):
        assert message.sequence == 1
        raise KeyboardInterrupt

    monkeypatch.setattr("cli.rpc_commands._output", interrupt)
    _invoke("call", "cmd", "Watch", "--request", '{"topic":"cancel"}', code=130)
    assert peer.closed.wait(3)
    assert not peer.calls
