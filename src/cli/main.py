"""Single current wind-hub CLI without legacy Repository/YAML publication commands."""

from __future__ import annotations

import asyncio
import json
import os
import shlex
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import grpc
import typer
import yaml
from google.protobuf.json_format import MessageToDict
from typer import _click as click
from typer.core import TyperGroup

from cli.configuration_commands import configuration
from cli.network_commands import net
from cli.rpc_commands import rpc
from contracts import common_pb2 as common_pb
from contracts import common_pb2_grpc as common_rpc
from core.infrastructure.service_endpoint import validate_service_endpoint
from deployment import service as deployment_service

_DEFAULT_CONFIG = Path("/opt/wind-hub/deploy/cli.yaml")


def _bootstrap(path: Path) -> dict[str, Any]:
    """Validate the CLI-owned bootstrap before passing typed deployment settings."""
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


def _deployment_settings(path: Path | None) -> deployment_service.DeploymentSettings:
    """Adapt CLI-specific YAML to a UI-independent deployment input contract."""
    source_path = path or Path(os.environ.get("WIND_HUB_CLI_BOOTSTRAP", _DEFAULT_CONFIG))
    source = _bootstrap(source_path)
    return deployment_service.DeploymentSettings(
        configuration_endpoint=source["configuration"]["endpoint"],
        compose_file=Path(source["docker"]["compose_file"]),
        project=source["docker"]["project"],
        input_files=(source_path,),
        enable_evaluator=os.environ.get("WIND_HUB_ENABLE_EE") == "1",
    )


app = typer.Typer(no_args_is_help=True, add_completion=False)
services = typer.Typer(help="Inspect and manage business OCI services.")
deployment = typer.Typer(help="Deploy or inspect the isolated business Compose project.")
app.add_typer(rpc)
app.add_typer(net, name="net")
app.add_typer(configuration, name="config")
app.add_typer(services, name="service")
app.add_typer(deployment, name="deploy")


def _deployment_call(operation: Any, *args: Any, **kwargs: Any) -> Any:
    """Only the CLI translates domain failures to terminal exit semantics."""
    try:
        return operation(*args, **kwargs)
    except deployment_service.DeploymentExecutionError as exc:
        raise typer.Exit(code=exc.code) from exc
    except (deployment_service.DeploymentError, OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc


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
    action: str = typer.Argument(..., help="up, stop, start, ps, logs"),
    service: str = typer.Argument(..., help="explicit business service name"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Operate one authorized service through the Deployment application."""

    def execute() -> None:
        deployment_service.validate_service_selection(action, service)
        deployment_service.operate_service(action, service, _deployment_settings(config))

    _deployment_call(execute)


@deployment.command("validate")
def deploy_validate(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Validate Compose and live Configuration through shared deployment logic."""
    _deployment_call(lambda: deployment_service.validate(_deployment_settings(config)))


@deployment.command("plan")
def deploy_plan(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """List declared business services."""
    plan = _deployment_call(lambda: deployment_service.plan(_deployment_settings(config)))
    print(json.dumps(plan))


@deployment.command("managed")
def deploy_managed(
    action: str = typer.Argument(..., help="plan, install, start, stop"),
    names: list[str] = typer.Argument(..., help="Services from one project"),
    digest: str = typer.Option("", "--digest"),
    limits: list[str] | None = typer.Option(None, "--limit", help="service:millicpu:memory_bytes"),
    infra: list[str] | None = typer.Option(None, "--managed-infra", help="service:kind"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Preview or execute an explicit lifecycle action against a confirmed plan."""

    def execute() -> dict[str, Any]:
        resources = []
        for item in limits or ():
            name, cpu, memory = item.split(":")
            resources.append((name, int(cpu), int(memory)))
        instances = []
        for item in infra or ():
            name, kind = item.split(":")
            instances.append((name, kind))
        settings = replace(
            _deployment_settings(config),
            managed_infrastructure=tuple(instances),
            resource_limits=tuple(resources),
        )
        if action == "plan" and not digest:
            return deployment_service.managed_plan(names, settings)
        operations = {
            "install": deployment_service.create_stopped,
            "start": deployment_service.start_managed,
            "stop": deployment_service.stop_managed,
        }
        if action not in operations or not digest:
            raise deployment_service.DeploymentError(
                "expected plan or explicit action with --digest"
            )
        return operations[action](names, digest, settings)

    print(json.dumps(_deployment_call(execute)))


@deployment.command("up")
def deploy_up(
    names: list[str] | None = typer.Argument(None, help="Explicit business service names"),
    all_services: bool = typer.Option(False, "--all", help="All configured business services"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Start requested business services using the shared safe deployment contract."""
    _deployment_call(
        lambda: deployment_service.up(
            list(names or []), all_services=all_services, settings=_deployment_settings(config)
        )
    )


@deployment.command("status")
def deploy_status(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Inspect only business Compose services."""
    _deployment_call(lambda: deployment_service.status(_deployment_settings(config)))


@deployment.command("down")
def deploy_down(
    confirm: bool = typer.Option(False, "--yes", help="Explicitly stop the business project"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Stop business project without deleting persistent data."""
    _deployment_call(
        lambda: deployment_service.down(confirm=confirm, settings=_deployment_settings(config))
    )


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
