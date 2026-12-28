"""受管配置转换和部署库查询。"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from deployment.service import DeploymentSettings, EngineUnavailableError
from web_server.application.use_cases.deployment import HostUnavailableError
from web_server.domain.exceptions import Reason


def settings(config: dict[str, Any], names: list[str]) -> DeploymentSettings:
    budgets: list[tuple[str, int, int]] = []
    for name in names:
        cpu, memory = config["limits"][name]
        budgets.append((name, cpu, memory))
    return DeploymentSettings(
        docker_context=config.get("docker_context", ""),
        engine_id=config.get("engine_id", ""),
        configuration_endpoint=config["configuration_endpoint"],
        compose_file=Path(config["compose_file"]),
        project=config.get("project", "windhub-business"),
        enable_evaluator=config.get("enable_evaluator", False),
        managed_infrastructure=tuple(config.get("infrastructure", {}).items()),
        input_files=tuple(Path(v) for v in config.get("input_files", [])),
        resource_limits=tuple(budgets),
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


def host_plan(
    config: dict[str, Any], compose: dict[str, Any], selected: list[str]
) -> tuple[dict[str, list[str]], dict[str, DeploymentSettings], dict[str, str]]:
    from deployment.service import host_batches, managed_plan
    from web_server.domain.services.deployment import owner, registered

    assignments = {service: owner(config, compose, service)["hostname"] for service in selected}
    groups = host_batches(selected, compose["doc"]["services"], assignments)
    registry = registered(config)
    setups = {host: settings(registry[host], names) for host, names in groups.items()}
    batch = {
        host: managed_plan(names, setups[host])["plan_digest"] for host, names in groups.items()
    }
    return groups, setups, batch


def install_hosts(
    groups: dict[str, list[str]],
    setups: dict[str, DeploymentSettings],
    batch: dict[str, str],
    record: Callable[[str, list[str], str, dict[str, dict[str, Any]] | None], None],
    run_host: Callable[[Callable[[], dict[str, Any]]], dict[str, Any]],
) -> dict[str, tuple[str, str]]:
    from deployment.service import HostExecutionError, create_stopped, execute_hosts
    from web_server.domain.exceptions import RejectedError

    try:
        return execute_hosts(
            groups,
            lambda host, names: run_host(lambda: create_stopped(names, batch[host], setups[host])),
            record,
        )
    except HostExecutionError as exc:
        done = "、".join(exc.completed) or "无"
        raise RejectedError(
            Reason.UNAVAILABLE, f"已完成主机 {done}，请核对 {exc.host}，后续主机未执行"
        ) from exc
