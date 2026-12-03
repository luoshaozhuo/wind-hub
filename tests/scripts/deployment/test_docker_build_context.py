"""DEP-TC-006-01：错误 Docker 构建上下文必须失败。

在可用 Docker daemon 上实际运行负面构建，不能把静态 Dockerfile
存在检查或 subprocess 模拟当作执行证据。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.docker]

_REPO_ROOT = Path(__file__).resolve().parents[3]


def test_deploy_context_cannot_build_root_source_image() -> None:
    """错误上下文必须因缺少根目录构建输入而失败。"""
    if shutil.which("docker") is None:
        pytest.skip("BLOCKED: real Docker CLI unavailable")
    probe = subprocess.run(
        ["docker", "info", "--format", "{{.ServerVersion}}"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    if probe.returncode:
        pytest.skip("BLOCKED: real Docker daemon unavailable")

    result = subprocess.run(
        ["docker", "build", "--progress=plain", "-f", "deploy/Dockerfile", "deploy"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, "incorrect context unexpectedly built an image"
    assert any(
        source in output
        for source in ("pyproject.toml", "poetry.lock", "README.md", "src", "generate_rpc.py")
    ), f"failed for unrelated reason, not missing root build input: {output[-3000:]}"
