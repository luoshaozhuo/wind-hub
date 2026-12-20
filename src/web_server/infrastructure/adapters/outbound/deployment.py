"""受管配置转换和部署库查询。"""

from pathlib import Path
from typing import Any

from deployment.service import DeploymentSettings, EngineUnavailableError
from web_server.application.use_cases.deployment import HostUnavailableError


def settings(config: dict[str, Any], names: list[str]) -> DeploymentSettings:
    return DeploymentSettings(
        docker_context=config.get("docker_context", ""),
        engine_id=config.get("engine_id", ""),
        configuration_endpoint=config["configuration_endpoint"],
        compose_file=Path(config["compose_file"]),
        project="windhub-business",
        enable_evaluator=config.get("enable_evaluator", False),
        managed_infrastructure=tuple(config.get("infrastructure", {}).items()),
        input_files=tuple(Path(v) for v in config.get("input_files", [])),
        resource_limits=tuple((name, *config["limits"][name]) for name in names),
    )


def observe(entry: dict[str, Any], name: str) -> dict[str, Any]:
    from deployment.service import managed_plan

    try:
        return managed_plan([name], settings(entry, [name]))
    except EngineUnavailableError as exc:
        raise HostUnavailableError(entry["hostname"]) from exc


def verify(entry: dict[str, Any], local: dict[str, str], remote: dict[str, str]) -> None:
    from deployment.service import verify_domain_owners

    try:
        verify_domain_owners(settings(entry, []), local, remote)
    except EngineUnavailableError as exc:
        raise HostUnavailableError(entry["hostname"]) from exc
