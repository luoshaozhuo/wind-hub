"""部署命令及部署错误的终端翻译。"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import typer

from cli.deployment_config import _deployment_settings
from deployment import service as deployment_service

deployment = typer.Typer(help="Deploy or inspect the isolated business Compose project.")


def deployment_call(operation: Any, *args: Any, **kwargs: Any) -> Any:
    """Only the CLI translates domain failures to terminal exit semantics."""
    try:
        return operation(*args, **kwargs)
    except deployment_service.DeploymentExecutionError as exc:
        raise typer.Exit(code=exc.code) from exc
    except (deployment_service.DeploymentError, OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc


@deployment.command("validate")
def deploy_validate(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Validate Compose and live Configuration through shared deployment logic."""
    deployment_call(lambda: deployment_service.validate(_deployment_settings(config)))


@deployment.command("plan")
def deploy_plan(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """List declared business services."""
    plan = deployment_call(lambda: deployment_service.plan(_deployment_settings(config)))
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

    print(json.dumps(deployment_call(execute)))


@deployment.command("up")
def deploy_up(
    names: list[str] | None = typer.Argument(None, help="Explicit business service names"),
    all_services: bool = typer.Option(False, "--all", help="All configured business services"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Start requested business services using the shared safe deployment contract."""
    deployment_call(
        lambda: deployment_service.up(
            list(names or []), all_services=all_services, settings=_deployment_settings(config)
        )
    )


@deployment.command("status")
def deploy_status(
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Inspect only business Compose services."""
    deployment_call(lambda: deployment_service.status(_deployment_settings(config)))


@deployment.command("down")
def deploy_down(
    confirm: bool = typer.Option(False, "--yes", help="Explicitly stop the business project"),
    config: Path | None = typer.Option(None, "--config"),
) -> None:
    """Stop business project without deleting persistent data."""
    deployment_call(
        lambda: deployment_service.down(confirm=confirm, settings=_deployment_settings(config))
    )
