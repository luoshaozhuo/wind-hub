"""冻结调用方输入并核实本地或远端挂载身份。"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from core.infrastructure.service_endpoint import validate_service_endpoint
from deployment.domain.services.policy import _BUSINESS, DeploymentError
from deployment.infrastructure.adapters.outbound.docker import _docker


def _fingerprints(paths: tuple[Path, ...]) -> tuple[tuple[int, int, str], ...]:
    """Capture immutable input identity and bytes; reject symlink or missing data."""
    result: list[tuple[int, int, str]] = []
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise DeploymentError("deployment input is not a regular file")
        stat = path.stat()
        result.append((stat.st_dev, stat.st_ino, hashlib.sha256(path.read_bytes()).hexdigest()))
    return tuple(result)


def validate_project(project: str) -> None:
    """演练项目必须由可信启动环境和部署输入共同指定。"""
    pinned = os.environ.get("WIND_HUB_DEPLOYMENT_TEST_PROJECT")
    if pinned is None and project == "windhub-business":
        return
    if (
        not pinned
        or project != pinned
        or not re.fullmatch(r"windhub-d12-[a-z0-9]{12,40}-(cli|web)", pinned)
    ):
        raise DeploymentError("expected windhub-business or the pinned isolated project")


@dataclass(frozen=True, slots=True)
class DeploymentSettings:
    """Caller-owned configuration, independent of CLI files or framework."""

    configuration_endpoint: str
    compose_file: Path
    project: str
    input_files: tuple[Path, ...] = ()
    enable_evaluator: bool = False
    managed_infrastructure: tuple[tuple[str, str], ...] = ()
    resource_limits: tuple[tuple[str, int, int], ...] = ()
    docker_context: str = ""
    engine_id: str = ""
    _input_snapshot: tuple[tuple[int, int, str], ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        validate_service_endpoint(self.configuration_endpoint)
        if self.docker_context and (
            not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", self.docker_context)
            or not self.engine_id
        ):
            raise DeploymentError("Docker context requires a pinned engine identity")
        validate_project(self.project)
        if len(dict(self.managed_infrastructure)) != len(self.managed_infrastructure):
            raise DeploymentError("duplicate infrastructure identity")
        for name, kind in self.managed_infrastructure:
            if (
                kind not in {"redis", "nats", "kafka", "tdengine"}
                or not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", name)
                or name in _BUSINESS | {"configuration", "cli", "web-server"}
            ):
                raise DeploymentError("invalid infrastructure role")
        if len({n for n, _, _ in self.resource_limits}) != len(self.resource_limits) or any(
            type(cpu) is not int or type(memory) is not int or cpu < 1 or memory < 6 * 1024**2
            for _, cpu, memory in self.resource_limits
        ):
            raise DeploymentError("invalid CPU or memory budget")
        if not self.compose_file.is_absolute():
            raise DeploymentError("Compose file must be absolute")
        paths = (self.compose_file, self.compose_file.parent / ".env", *self.input_files)
        object.__setattr__(self, "_input_snapshot", _fingerprints(paths))


def _bind_identity(
    settings: DeploymentSettings, path: Path, read_only: bool
) -> tuple[int, int, str]:
    """仅对本机套接字使用本机路径。SSH 上下文在目标机只读验证，不创建缺失路径。"""
    import os
    from urllib.parse import urlsplit

    if not path.is_absolute() or ".." in path.parts or any(ord(ch) < 32 for ch in str(path)):
        raise DeploymentError("invalid bind source")
    context = settings.docker_context or os.environ.get("DOCKER_CONTEXT", "")
    if context:
        endpoint = _docker(
            ["docker", "context", "inspect", context, "--format", "{{.Endpoints.docker.Host}}"]
        )
    elif os.environ.get("DOCKER_HOST"):
        endpoint = os.environ["DOCKER_HOST"]
    else:
        endpoint = _docker(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]
        )
    if endpoint.startswith("unix://"):
        if path.resolve() != path or not (path.is_file() or path.is_dir()):
            raise DeploymentError("unverified host mount")
        if read_only and path.is_file():
            return _fingerprints((path,))[0]
        stat = path.stat()
        return (stat.st_dev, stat.st_ino, "directory" if path.is_dir() else "file")
    url = urlsplit(endpoint)
    if (
        not settings.docker_context
        or not settings.engine_id
        or url.scheme != "ssh"
        or url.password is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
        or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.:-]*", url.hostname or "")
        or (
            url.username is not None
            and not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", url.username)
        )
    ):
        raise DeploymentError("bind source requires a verified Docker SSH context")
    # 固定命令，目录名只作为标准输入。禁止交互、转发和未登记的主机密钥。
    args = [
        "ssh",
        "-T",
        "-oBatchMode=yes",
        "-oStrictHostKeyChecking=yes",
        "-oClearAllForwardings=yes",
        "-oForwardAgent=no",
        "-oConnectTimeout=5",
    ]
    if url.port is not None:
        args.extend(["-p", str(url.port)])
    if url.username:
        args.extend(["-l", url.username])
    probe = """set -eu
IFS= read -r src
IFS= read -r mode
test "$(realpath -e -- "$src")" = "$src"
docker info --format '{{.ID}}'
stat -c '%d %i' -- "$src"
if test -d "$src"; then echo directory
elif test -f "$src"; then
    if test "$mode" = ro; then sha256sum < "$src"; else echo file; fi
else exit 1; fi"""
    try:
        result = subprocess.run(
            [*args, "--", str(url.hostname), probe],
            input=str(path) + "\n" + ("ro" if read_only else "rw") + "\n",
            text=True,
            capture_output=True,
            check=True,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise DeploymentError("target bind verification failed") from exc
    lines = result.stdout.splitlines()
    if (
        len(lines) != 3
        or lines[0] != settings.engine_id
        or not re.fullmatch(r"[0-9]+ [0-9]+", lines[1])
    ):
        raise DeploymentError("unexpected bind mount authority")
    value = lines[2]
    if value != "directory" and not (
        re.fullmatch(r"[0-9a-f]{64}  -", value) if read_only else value == "file"
    ):
        raise DeploymentError("invalid target mount evidence")
    device, inode = lines[1].split()
    return int(device), int(inode), value.split()[0]
