"""使用隔离回环 gRPC 对端证明 CLI 的身份与单次调用边界。"""

import json
import os
import signal
import subprocess
import sys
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


def _field(number, data):
    """独立编码标准 Reflection 长度前缀字段，不复用 CLI 动态描述。"""
    size = len(data)
    prefix = bytearray([(number << 3) | 2])
    while size >= 128:
        prefix.append(128 | (size & 127))
        size >>= 7
    prefix.append(size)
    return bytes(prefix) + data


class _Peer(common_pb2_grpc.CommonServiceServicer, commander_pb2_grpc.CommanderServiceServicer):
    def __init__(self):
        self.closed = threading.Event()
        self.streaming = threading.Event()
        self.sent = 0
        self.watches = []
        self.calls = []
        self.identity = "cmd"
        self.echo = TOKEN
        self.authorization = []
        self.version = "1"

    def reflect(self, requests, context):
        if dict(context.invocation_metadata()).get("authorization") != f"Bearer {TOKEN}":
            context.abort(grpc.StatusCode.UNAUTHENTICATED, TOKEN)
        if self.discovery == "denied":
            context.abort(grpc.StatusCode.PERMISSION_DENIED, TOKEN)
        files = [common_pb2.DESCRIPTOR]
        if self.discovery != "common":
            files.append(commander_pb2.DESCRIPTOR)
        registry = {
            service.full_name.encode(): file.serialized_pb
            for file in files
            for service in file.services_by_name.values()
        }
        for query in requests:
            if query == _field(7, b""):
                yield _field(6, b"".join(_field(1, _field(1, name)) for name in registry))
                continue
            for name, data in registry.items():
                if query == _field(4, name):
                    if self.discovery == "drift":
                        data = data.replace(b"SubmitCommands", b"SubmitCommandX")
                    yield _field(4, _field(1, data))
                    break
            else:
                context.abort(grpc.StatusCode.INVALID_ARGUMENT, "unknown query")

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

    def SetTaskState(self, request, context):  # noqa: N802 -- gRPC 方法名
        self.authorization.append(dict(context.invocation_metadata()).get("authorization"))
        return commander_pb2.CommandTaskState(task_id=request.task_id, desired=request.running)

    def SubmitCommands(self, request, context):  # noqa: N802
        self.authorization.append(dict(context.invocation_metadata()).get("authorization"))
        self.calls.append(request)
        if request.request_id == "lost":
            context.abort(grpc.StatusCode.UNAVAILABLE, TOKEN)
        return commander_pb2.SubmitCommandsResponse(
            request_id=request.request_id, accepted=True, state="ACCEPTED", message=self.echo
        )

    def Watch(self, request, context):  # noqa: N802
        self.watches.append(request.topic)
        if request.topic == "slow":
            context.add_callback(self.closed.set)
            frame = common_pb2.WatchFrame(topic=request.topic, sequence=1)
            frame.emitted_at.GetCurrentTime()
            frame.data.Pack(common_pb2.GetServiceStatusResponse(config_hash="a" * 64))
            yield frame
            yield common_pb2.WatchFrame(
                topic=request.topic,
                sequence=4,
                gap=common_pb2.WatchGap(lost_count=2, count_known=True),
            )
            # 不消费 stdout 时，阻塞必须传递至独立进程对端，不能吞帧后无限缓存。
            frame.data.Pack(common_pb2.GetServiceStatusResponse(config_hash="b" * 65536))
            for sequence in range(5, 2053):
                if not context.is_active():
                    return
                frame.sequence = sequence
                self.sent += 1
                if self.sent == 4:
                    self.streaming.set()
                yield frame
            return
        if request.topic == "disconnect":
            yield common_pb2.WatchFrame(topic=request.topic, sequence=1)
            context.abort(grpc.StatusCode.UNAVAILABLE, TOKEN)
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
def peer(monkeypatch, request):
    target = _Peer()
    with ThreadPoolExecutor(max_workers=3) as executor:
        server = grpc.server(executor)
        common_pb2_grpc.add_CommonServiceServicer_to_server(target, server)
        commander_pb2_grpc.add_CommanderServiceServicer_to_server(target, server)
        if hasattr(request, "param"):
            target.discovery = "both"
            handler = grpc.stream_stream_rpc_method_handler(target.reflect)
            server.add_generic_rpc_handlers(
                (
                    grpc.method_handlers_generic_handler(
                        f"grpc.reflection.{request.param}.ServerReflection",
                        {"ServerReflectionInfo": handler},
                    ),
                )
            )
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


@pytest.mark.parametrize("peer", ["v1", "v1alpha"], indirect=True)
def test_registered_contract_and_failed_discovery_never_submit(peer):
    peer.discovery = "common"
    (catalog,) = _invoke("interfaces", "cmd")
    assert catalog["source"] == "REMOTE_REFLECTION"
    assert catalog["reflection"] == "AVAILABLE"
    assert {item["method"].split("/")[-1] for item in catalog["methods"]} == {
        method.name
        for service in common_pb2.DESCRIPTOR.services_by_name.values()
        for method in service.methods
    }
    for state, error in (
        ("common", "METHOD_NOT_FOUND"),
        ("denied", "PERMISSION_DENIED"),
        ("drift", "SERVICE_ID_OR_CONTRACT_MISMATCH"),
    ):
        peer.discovery = state
        result = CliRunner().invoke(app, ["call", "cmd", "SubmitCommands"])
        assert result.exit_code == 2 and error in result.output
        assert TOKEN not in result.output and not peer.calls
    peer.discovery = "both"
    (catalog,) = _invoke("interfaces", "cmd", "SubmitCommands")
    (method,) = catalog["methods"]
    assert method["advertised"] and method["function"] == "NOT_DOCUMENTED"
    assert method["input"]["type"] == commander_pb2.SubmitCommandsRequest.DESCRIPTOR.full_name
    assert method["output"]["type"] == commander_pb2.SubmitCommandsResponse.DESCRIPTOR.full_name
    assert not method["client_streaming"] and not method["server_streaming"]
    _invoke("call", "cmd", "SubmitCommands", "--request", '{"requestId":"recovered"}')
    assert [request.request_id for request in peer.calls] == ["recovered"]


def test_discovery_and_call_credentials_are_separate_and_redacted(peer, monkeypatch):
    target = json.loads(os.environ["WIND_HUB_CLI_SERVICE_TARGETS"])
    action = "test-action-" + "a" * 36
    target["cmd"].update(query_token_ref="CLI_TEST_TOKEN", auth_token_ref="CLI_ACTION")
    monkeypatch.setenv("WIND_HUB_CLI_SERVICE_TARGETS", json.dumps(target))
    monkeypatch.setenv("CLI_ACTION", action)
    peer.echo = f"{TOKEN} {action}"
    (reply,) = _invoke("call", "cmd", "SubmitCommands")
    assert reply["message"] == "[REDACTED] [REDACTED]"
    assert peer.authorization == [f"Bearer {action}"]
    monkeypatch.delenv("CLI_TEST_TOKEN")
    _invoke("call", "cmd", "SubmitCommands", code=2)
    assert len(peer.calls) == 1


def test_watch_slow_cli_process_interrupt_and_explicit_recovery(peer):
    """独立进程真实管道背压，SIGINT 后检查远端取消、断流零重订与手工恢复。"""
    command = [
        sys.executable,
        "-u",
        "-m",
        "cli",
        "call",
        "cmd",
        "Watch",
        "--request",
        '{"topic":"slow"}',
    ]
    with subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ) as child:
        try:
            assert peer.streaming.wait(15)
            assert not peer.closed.wait(0.5)
            assert child.poll() is None and 4 <= peer.sent < 2048
            child.send_signal(signal.SIGINT)
            stdout, stderr = child.communicate(timeout=10)
            assert child.returncode == 130, stderr[-500:]
            assert TOKEN.encode() not in stdout + stderr
            assert peer.closed.wait(3)
            first, gap = (json.loads(line) for line in stdout.splitlines()[:2])
            assert first["sequence"] == "1" and first["emitted_at"]
            assert first["data"]["config_hash"] == "a" * 64
            assert gap["sequence"] == "4" and gap["gap"]["lost_count"] == "2"
            assert "data" not in gap
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
    (last,) = _invoke("call", "cmd", "Watch", "--request", '{"topic":"disconnect"}', code=3)
    assert last["sequence"] == "1"
    assert peer.watches == ["slow", "disconnect"]
    frames = _invoke("call", "cmd", "Watch", "--request", '{"topic":"service.status"}')
    assert [item["sequence"] for item in frames] == ["1", "4"]
    assert peer.watches == ["slow", "disconnect", "service.status"]
    assert not peer.calls


def test_task_token_is_used_only_for_set_task_state(peer, monkeypatch):
    target = json.loads(os.environ["WIND_HUB_CLI_SERVICE_TARGETS"])
    target["cmd"]["task_token_ref"] = "TASK_GRANT"
    monkeypatch.setenv("WIND_HUB_CLI_SERVICE_TARGETS", json.dumps(target))
    monkeypatch.setenv("TASK_GRANT", "t" * 40)
    _invoke("call", "cmd", "SetTaskState")
    _invoke("call", "cmd", "SubmitCommands")
    assert peer.authorization == ["Bearer " + "t" * 40, f"Bearer {TOKEN}"]
