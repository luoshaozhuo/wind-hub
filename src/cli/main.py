"""Single current wind-hub CLI without legacy Repository/YAML publication commands."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import grpc
import typer
import yaml
from google.protobuf.json_format import MessageToDict

from cli.current_configuration_commands import configuration
from contracts import common_pb2 as common_pb
from contracts import common_pb2_grpc as common_rpc
from core.infrastructure.service_endpoint import validate_service_endpoint


app = typer.Typer(no_args_is_help=True, add_completion=False)
services = typer.Typer(help="Inspect and manage business OCI services.")
app.add_typer(configuration, name="config")
app.add_typer(services, name="service")

_BUSINESS = frozenset({
    "collector-realtime", "collector-reliable", "sink", "storage",
    "commander", "gateway-g1", "gateway-g2", "data-generator",
})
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
                    common_pb.Empty(), timeout=10, metadata=metadata,
                ),
                stub.GetServiceStatus(
                    common_pb.Empty(), timeout=10, metadata=metadata,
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
    source = _cli_config(config)
    docker = source["docker"]
    command = [
        "docker", "compose", "-p", docker["project"],
        "-f", docker["compose_file"],
    ]
    if action == "up":
        command.extend(("up", "-d", "--no-deps", service))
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


def main() -> None:
    app()


if __name__ == "__main__":
    main()
