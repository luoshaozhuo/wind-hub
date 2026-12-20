"""只在 CLI 边界解析本地启动配置。"""

import os
from pathlib import Path
from typing import Any

import yaml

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
