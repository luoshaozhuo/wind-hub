"""Single current wind-hub CLI without legacy Repository/YAML publication commands."""

from __future__ import annotations

import asyncio
import fcntl
import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

import grpc
import typer
import yaml
from google.protobuf.json_format import MessageToDict
from typer import _click as click
from typer.core import TyperGroup

from cli.configuration_commands import configuration
from contracts import common_pb2 as common_pb
from contracts import common_pb2_grpc as common_rpc
from contracts import configuration_pb2 as configuration_pb
from contracts import configuration_pb2_grpc as configuration_rpc
from core.infrastructure.service_endpoint import validate_service_endpoint

app = typer.Typer(no_args_is_help=True, add_completion=False)
services = typer.Typer(help="Inspect and manage business OCI services.")
deployment = typer.Typer(help="Deploy or inspect the isolated business Compose project.")
app.add_typer(configuration, name="config")
app.add_typer(services, name="service")
app.add_typer(deployment, name="deploy")

_BUSINESS = frozenset(
    {
        "collector-realtime",
        "collector-reliable",
        "sink",
        "storage",
        "commander",
        "gateway-g1",
        "gateway-g2",
        "data-generator",
        "energy-manager",
    }
)
_DEFAULT_CONFIG = Path("/opt/wind-hub/deploy/cli.yaml")


def _bootstrap(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.is_symlink():
        raise ValueError("CLI bootstrap YAML does not exist or is a symlink")
    source = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(source, dict):
        raise ValueError("CLI bootstrap must be a mapping")
    if set(source) != {"schema_version", "file_version", "configuration", "docker"}:
        raise ValueError("CLI bootstrap has unexpected fields")
    if source["schema_version"] != "1.0.0":
        raise ValueError("unsupported CLI bootstrap schema")
    if not isinstance(source["file_version"], str):
        raise ValueError("CLI file_version is required")
    config = source["configuration"]
    docker = source["docker"]
    if not isinstance(config, dict) or set(config) != {"endpoint"}:
        raise ValueError("CLI Configuration endpoint is missing")
    validate_service_endpoint(config["endpoint"])
    if not isinstance(docker, dict) or set(docker) != {"compose_file", "project"}:
        raise ValueError("CLI Docker parameters must be explicit")
    if docker["project"] != "windhub-business":
        raise ValueError("CLI may only manage windhub-business Compose project")
    compose = Path(docker["compose_file"])
    if not compose.is_absolute() or compose.is_symlink() or not compose.is_file():
        raise ValueError("CLI Compose file must be an absolute regular file")
    return source


def _cli_config(path: Path | None) -> dict[str, Any]:
    return _bootstrap(path or Path(os.environ.get("WIND_HUB_CLI_BOOTSTRAP", _DEFAULT_CONFIG)))


@services.command("status")
def status(
    endpoint: str = typer.Option(..., "--endpoint", help="business host:port"),
    token_env: str | None = typer.Option(None, "--token-env"),
) -> None:
    """Read actual current Common service health."""
    validate_service_endpoint(endpoint)
    token = os.environ.get(token_env, "") if token_env else ""
    if token_env and len(token) < 32:
        raise typer.BadParameter("service caller Bearer token is missing")
    metadata = (("authorization", f"Bearer {token}"),) if token else None

    async def invoke() -> dict[str, Any]:
        async with grpc.aio.insecure_channel(endpoint) as channel:
            stub = common_rpc.CommonServiceStub(channel)
            info, health = await asyncio.gather(
                stub.GetServiceInfo(
                    common_pb.Empty(),
                    timeout=10,
                    metadata=metadata,
                ),
                stub.GetServiceStatus(
                    common_pb.Empty(),
                    timeout=10,
                    metadata=metadata,
                ),
            )
            return {
                "service": MessageToDict(info, preserving_proto_field_name=True),
                "status": MessageToDict(health, preserving_proto_field_name=True),
            }

    try:
        print(json.dumps(asyncio.run(invoke()), indent=2, ensure_ascii=False))
    except (grpc.RpcError, ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc


@services.command("compose")
def compose(
    action: str = typer.Argument(..., help="up, down, start, stop, ps, logs"),
    service: str = typer.Argument(..., help="explicit business service name"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Operate one business service; Configuration and infra are excluded."""
    if action not in {"up", "stop", "start", "ps", "logs"}:
        raise typer.BadParameter("only up/stop/start/ps/logs are allowed")
    if service not in _BUSINESS:
        raise typer.BadParameter("Configuration and infrastructure are not CLI-managed")
    command, available = _business_compose_command(config)
    if service not in available:
        raise typer.BadParameter("business service is not present in Compose")
    if action in {"up", "start"}:
        _guarded_business_up(command, [service], config, action=action)
        return
    elif action == "logs":
        command.extend(("logs", "--tail", "100", "--", service))
    else:
        command.extend((action, service))
    try:
        result = subprocess.run(
            command,
            check=False,
            timeout=120,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise typer.BadParameter(str(exc)) from exc
    if result.returncode:
        raise typer.Exit(code=result.returncode)


def _check_sink_container_owner(service_id: str) -> None:
    """Reject another local Docker project's active copy of the same Sink."""
    listed = subprocess.run(
        ["docker", "ps", "--quiet", "--filter", "label=com.docker.compose.service=sink"],
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    ids = listed.stdout.split()
    if not ids:
        return
    inspected = subprocess.run(
        ["docker", "inspect", "--format", "{{json .}}", *ids],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    same_project_owners = 0
    for raw in inspected.stdout.splitlines():
        item = json.loads(raw)
        settings = item.get("Config") or {}
        labels = settings.get("Labels") or {}
        env = dict(
            entry.split("=", 1)
            for entry in settings.get("Env") or []
            if isinstance(entry, str) and "=" in entry
        )
        if env.get("SERVICE_ID") != service_id:
            continue
        if labels.get("com.docker.compose.project") != "windhub-business":
            raise ValueError("another active Docker deployment already owns this Sink Service ID")
        same_project_owners += 1
    if same_project_owners > 1:
        raise ValueError("multiple running copies of the same Sink are not permitted")


def _configuration_ready(config: Path | None, selected: list[str]) -> str:
    """Verify each selected service against live Configuration before Docker up."""
    bootstrap = _cli_config(config)
    command, _ = _business_compose_command(config)
    try:
        resolved = subprocess.run(
            [*command, "config", "--format", "json"],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        services_config = json.loads(resolved.stdout)["services"]
        if not isinstance(services_config, dict):
            raise ValueError("resolved Compose services are invalid")
        roles: dict[str, configuration_pb.ServiceType.ValueType] = {
            "collector-realtime": configuration_pb.SERVICE_COLLECTOR,
            "collector-reliable": configuration_pb.SERVICE_COLLECTOR,
            "sink": configuration_pb.SERVICE_SINK,
            "storage": configuration_pb.SERVICE_STORAGE,
            "commander": configuration_pb.SERVICE_COMMANDER,
            "gateway-g1": configuration_pb.SERVICE_GATEWAY,
            "gateway-g2": configuration_pb.SERVICE_GATEWAY,
            "data-generator": configuration_pb.SERVICE_DATA_GENERATOR,
            "energy-manager": configuration_pb.SERVICE_ENERGY_MANAGER,
        }
        gateway_networks = {
            "gateway-g1": "plant_control",
            "gateway-g2": "device_field",
        }
        if all(name in services_config for name in gateway_networks):
            gateway_ids = [
                services_config[name]["environment"]["SERVICE_ID"] for name in gateway_networks
            ]
            if not all(isinstance(value, str) and value.strip() for value in gateway_ids):
                raise ValueError("Gateway Service ID is missing")
            if len(set(gateway_ids)) != len(gateway_ids):
                raise ValueError("G1 and G2 must use distinct Service IDs")
        # Validate the entire resolved deployment, not only services selected
        # by this invocation: a partial up must not hide duplicate identities.
        all_service_ids = [
            services_config[name]["environment"]["SERVICE_ID"]
            for name in sorted(set(services_config) & _BUSINESS)
        ]
        if any(not isinstance(value, str) or not value.strip() for value in all_service_ids):
            raise ValueError("business Compose contains a missing Service ID")
        if len(all_service_ids) != len(set(all_service_ids)):
            raise ValueError("business Compose has duplicate Service IDs")
        identities: list[tuple[str, configuration_pb.ServiceType.ValueType, str]] = []
        for name in selected:
            environment = services_config[name]["environment"]
            service_id = environment["SERVICE_ID"]
            if not isinstance(service_id, str) or not service_id.strip():
                raise ValueError(f"business Service ID is missing for {name}")
            if environment["CONFIGURATION_ENDPOINT"] != bootstrap["configuration"]["endpoint"]:
                raise ValueError(f"Configuration endpoint mismatch for {name}")
            identities.append((service_id, roles[name], name))
        if len({item[0] for item in identities}) != len(identities):
            raise ValueError("multiple business services use the same Service ID")
        for service_id, role, _name in identities:
            if role == configuration_pb.SERVICE_SINK:
                _check_sink_container_owner(service_id)
        with grpc.insecure_channel(bootstrap["configuration"]["endpoint"]) as channel:
            stub = configuration_rpc.ConfigurationServiceStub(channel)
            info = stub.GetDatabaseInfo(common_pb.Empty(), timeout=10)
            if not info.ready or len(info.config_hash) != 64:
                raise ValueError("Configuration is not READY or has no stable Hash")
            expected_hash = info.config_hash
            for service_id, role, service_name in identities:
                response = stub.GetServiceRuntimeConfig(
                    configuration_pb.GetServiceRuntimeConfigRequest(
                        service_id=service_id,
                        service_type=role,
                    ),
                    timeout=15,
                )
                if response.service_id != service_id or response.service_type != role:
                    raise ValueError(f"Configuration returned a mismatched service: {service_id}")
                branch = {
                    configuration_pb.SERVICE_COLLECTOR: "collector",
                    configuration_pb.SERVICE_SINK: "sink",
                    configuration_pb.SERVICE_STORAGE: "storage",
                    configuration_pb.SERVICE_COMMANDER: "commander",
                    configuration_pb.SERVICE_GATEWAY: "gateway",
                    configuration_pb.SERVICE_DATA_GENERATOR: "data_generator",
                    configuration_pb.SERVICE_ENERGY_MANAGER: "energy_manager",
                }[role]
                if response.WhichOneof("config") != branch:
                    raise ValueError(f"Configuration has no {branch} DTO for {service_id}")
                bind_host = (
                    response.energy_manager.service.bind_host
                    if role == configuration_pb.SERVICE_ENERGY_MANAGER
                    else getattr(response, branch).service.bind_host
                )
                if bind_host in {"127.0.0.1", "::1", "localhost"} or not bind_host:
                    raise ValueError(
                        f"{service_id}: loopback gRPC bind address is unreachable from "
                        "the Docker management bridge; provision Configuration first"
                    )
                if role == configuration_pb.SERVICE_GATEWAY:
                    network_name = gateway_networks[service_name]
                    network = (
                        services_config[service_name].get("networks", {}).get(network_name, {})
                    )
                    industrial_ip = network.get("ipv4_address")
                    opposite_network = next(
                        value for name, value in gateway_networks.items() if name != service_name
                    )
                    if opposite_network in services_config[service_name].get("networks", {}):
                        raise ValueError(
                            f"{service_id}: Gateway role cannot attach to " f"{opposite_network}"
                        )
                    if not isinstance(industrial_ip, str) or not industrial_ip:
                        raise ValueError(f"{service_id}: missing {network_name} industrial address")
                    for task in response.gateway.tasks:
                        if task.effective_enabled and task.listen_host != industrial_ip:
                            raise ValueError(
                                f"{service_id} Task {task.id} must bind {industrial_ip} "
                                f"on {network_name}; configured {task.listen_host!r}"
                            )
            latest = stub.GetDatabaseInfo(common_pb.Empty(), timeout=10)
            if not latest.ready or latest.config_hash != expected_hash:
                raise ValueError("Configuration changed during deployment preflight")
        return expected_hash
    except (
        grpc.RpcError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
        json.JSONDecodeError,
    ) as exc:
        raise typer.BadParameter(f"business deployment preflight failed: {exc}") from exc


def _business_compose_command(config: Path | None) -> tuple[list[str], set[str]]:
    """Resolve the single authorized project and only currently defined business services."""
    settings = _cli_config(config)
    compose_file = Path(settings["docker"]["compose_file"])
    document = yaml.safe_load(compose_file.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or not isinstance(document.get("services"), dict):
        raise typer.BadParameter("Compose must define a services mapping")
    env_file = compose_file.parent / ".env"
    if not env_file.is_file() or env_file.is_symlink():
        raise typer.BadParameter("business Compose requires a regular .env beside compose.yaml")
    defined = set(document["services"])
    available = defined & _BUSINESS
    if not available:
        raise typer.BadParameter("Compose has no managed business services")
    return [
        "docker",
        "compose",
        "-p",
        settings["docker"]["project"],
        "-f",
        str(compose_file),
        "--env-file",
        str(env_file),
    ], available


def _execute_compose(command: list[str]) -> None:
    """Run only an approved Compose operation and propagate its exit code."""
    try:
        result = subprocess.run(
            command,
            check=False,
            timeout=120,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise typer.BadParameter(str(exc)) from exc
    if result.returncode:
        raise typer.Exit(code=result.returncode)



def _guarded_business_up(
    command: list[str],
    selected: list[str],
    config: Path | None,
    *,
    action: str = "up",
) -> None:
    """Serialize cooperating local CLI deploys and reject changed input files.

    This guards one local Compose project, not ownership across remote Docker
    hosts or independent Configuration domains.
    """
    compose_file = Path(command[command.index("-f") + 1])
    env_file = Path(command[command.index("--env-file") + 1])
    bootstrap_file = config or Path(os.environ.get("WIND_HUB_CLI_BOOTSTRAP", _DEFAULT_CONFIG))
    paths = (compose_file, env_file, bootstrap_file)

    def fingerprints() -> tuple[tuple[int, int, str], ...]:
        result: list[tuple[int, int, str]] = []
        for path in paths:
            if path.is_symlink() or not path.is_file():
                raise typer.BadParameter("deployment input is no longer a regular file")
            stat = path.stat()
            result.append((stat.st_dev, stat.st_ino, hashlib.sha256(path.read_bytes()).hexdigest()))
        return tuple(result)

    with compose_file.open("rb") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        baseline = fingerprints()
        _execute_compose([*command, "config", "--quiet"])
        expected_hash = _configuration_ready(config, selected)
        if fingerprints() != baseline:
            raise typer.BadParameter("deployment inputs changed during preflight")
        try:
            endpoint = _cli_config(config)["configuration"]["endpoint"]
            with grpc.insecure_channel(endpoint) as channel:
                info = configuration_rpc.ConfigurationServiceStub(channel).GetDatabaseInfo(
                    common_pb.Empty(), timeout=10
                )
            if not info.ready or info.config_hash != expected_hash:
                raise ValueError("Configuration changed before deployment")
        except (grpc.RpcError, ValueError, OSError) as exc:
            raise typer.BadParameter(f"deployment Hash recheck failed: {exc}") from exc
        if action == "start":
            _execute_compose([*command, "start", *selected])
        else:
            _execute_compose(
                [*command, "up", "-d", "--no-deps", "--no-recreate", *selected]
            )


@deployment.command("validate")
def deploy_validate(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Validate Compose and the live authoritative Configuration ownership."""
    command, available = _business_compose_command(config)
    _execute_compose([*command, "config", "--quiet"])
    _configuration_ready(config, sorted(available))


@deployment.command("plan")
def deploy_plan(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """List only declared business services without contacting Configuration."""
    _, available = _business_compose_command(config)
    print(json.dumps({"project": "windhub-business", "services": sorted(available)}))


@deployment.command("up")
def deploy_up(
    names: list[str] | None = typer.Argument(None, help="Explicit business service names"),
    all_services: bool = typer.Option(False, "--all", help="All configured business services"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Start only requested business services from the authoritative Compose."""
    command, available = _business_compose_command(config)
    selected = list(names or [])
    if all_services and selected:
        raise typer.BadParameter("--all cannot be combined with named services")
    if all_services:
        selected = sorted(available)
    if not selected:
        raise typer.BadParameter("name at least one service or use --all")
    if len(selected) != len(set(selected)) or set(selected) - available:
        raise typer.BadParameter("unknown, duplicate or disabled Compose business service")
    _guarded_business_up(command, selected, config)


@deployment.command("status")
def deploy_status(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Inspect only the business Compose project."""
    command, _ = _business_compose_command(config)
    _execute_compose([*command, "ps"])


@deployment.command("down")
def deploy_down(
    confirm: bool = typer.Option(False, "--yes", help="Explicitly stop the business project"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Stop/remove business containers; never remove volumes or Configuration."""
    if not confirm:
        raise typer.BadParameter("deploy down requires explicit --yes")
    command, _ = _business_compose_command(config)
    _execute_compose([*command, "down"])


@services.command("info")
def service_info(
    endpoint: str = typer.Option(..., "--endpoint"),
    token_env: str | None = typer.Option(None, "--token-env"),
) -> None:
    """Read stable Common service identity without inferring Docker health."""
    validate_service_endpoint(endpoint)
    token = os.environ.get(token_env, "") if token_env else ""
    if token_env and len(token) < 32:
        raise typer.BadParameter("service caller Bearer token is missing")
    metadata = (("authorization", f"Bearer {token}"),) if token else None
    try:
        with grpc.insecure_channel(endpoint) as channel:
            reply = common_rpc.CommonServiceStub(channel).GetServiceInfo(
                common_pb.Empty(),
                timeout=10,
                metadata=metadata,
            )
        print(
            json.dumps(MessageToDict(reply, preserving_proto_field_name=True), ensure_ascii=False)
        )
    except (grpc.RpcError, ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc


@services.command("reload")
def reload_service(
    service_id: str = typer.Argument(...),
    endpoint: str = typer.Option(..., "--endpoint"),
    token_env: str = typer.Option(..., "--token-env"),
) -> None:
    """Use the same explicitly authorized RPC as config reload."""
    from cli.configuration_commands import service_reload

    service_reload(service_id, endpoint=endpoint, token_env=token_env)


def _command_tree(command: click.Command) -> dict[str, Any]:
    """Use the registered Typer command tree as the sole completion source."""
    if not isinstance(command, TyperGroup):
        return {}
    context = click.Context(command)
    commands: dict[str, Any] = {}
    for name in command.list_commands(context):
        child = command.get_command(context, name)
        if child is not None:
            commands[name] = _command_tree(child)
    return commands


def _run_shell_command(line: str) -> bool:
    """Execute a shell input without subprocesses, shell expansion or a second parser."""
    try:
        args = shlex.split(line)
    except ValueError as exc:
        click.echo(f"Invalid input: {exc}", err=True)
        return True
    if not args:
        return True
    if args[0] in {"exit", "quit"}:
        if len(args) == 1:
            return False
        click.echo("Usage: exit", err=True)
        return True
    if args[0] == "help":
        args = [*args[1:], "--help"]
    try:
        exit_code = app(args=args, standalone_mode=False)
    except click.ClickException as exc:
        exc.show()
    except typer.Abort:
        click.echo("Aborted.", err=True)
    else:
        # standalone_mode=False 时 Exit 不外抛，只以退出码返回。
        if isinstance(exit_code, int) and exit_code:
            click.echo(f"Command exited with status {exit_code}", err=True)
    return True


def _interactive() -> None:
    """Run an in-memory-history REPL backed by the same Typer commands as batch CLI."""
    from prompt_toolkit import PromptSession
    from prompt_toolkit.completion import NestedCompleter

    command = typer.main.get_command(app)
    names = _command_tree(command)
    names.update({"help": names.copy(), "exit": None, "quit": None})
    session: PromptSession[str] = PromptSession(
        completer=NestedCompleter.from_nested_dict(names),
    )
    click.echo("wind-hub interactive CLI. Type help for commands; exit to quit.")
    while True:
        try:
            line = session.prompt("wind-hub> ")
        except KeyboardInterrupt:
            continue
        except EOFError:
            break
        if not _run_shell_command(line):
            break


def main() -> None:
    if len(sys.argv) == 1 and sys.stdin.isatty() and sys.stdout.isatty():
        _interactive()
    else:
        app()


if __name__ == "__main__":
    main()
