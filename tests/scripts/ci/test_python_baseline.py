"""检查开发入口、依赖、静态工具与部署镜像的 Python 版本契约。"""

import re
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from scripts import ci_gate, dev

pytestmark = [pytest.mark.unit, pytest.mark.functional]
ROOT = Path(__file__).resolve().parents[3]


def test_python_baseline_is_consistent() -> None:
    assert sys.version_info[:2] == (3, 12)
    tools = ROOT / "scripts" / "ads_symbol_export"
    for folder in (ROOT, tools):
        config = tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))
        tool = config["tool"]
        assert tool["ruff"]["target-version"] == "py312"
        assert tool["mypy"]["python_version"] == "3.12"
        if folder == ROOT:
            assert tool["poetry"]["dependencies"]["python"] == ">=3.12,<3.13"
        else:
            assert config["project"]["requires-python"] == ">=3.12,<3.13"
    lock = tomllib.loads((ROOT / "poetry.lock").read_text(encoding="utf-8"))
    assert lock["metadata"]["python-versions"] == ">=3.12,<3.13"
    env = yaml.safe_load((tools / "environment.yml").read_text(encoding="utf-8"))
    assert "python=3.12" in env["dependencies"]


def test_ci_and_oci_use_the_supported_python() -> None:
    versions = []
    for path in (ROOT / ".github" / "workflows").glob("*.yml"):
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        for job in workflow["jobs"].values():
            for step in job.get("steps", []):
                if step.get("uses", "").startswith("actions/setup-python@"):
                    versions.append(step["with"]["python-version"])
    assert set(versions) == {"3.12"}
    dockerfile = (ROOT / "deploy" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(
        r"^FROM python:3\.12\.\d+-slim@sha256:[a-f0-9]{64} AS python-base$",
        dockerfile,
        re.MULTILINE,
    )
    assert re.findall(r"^FROM python-base(.*)$", dockerfile, re.MULTILINE) == [
        " AS locked-requirements",
        " AS contract-bindings",
        "",
    ]


@pytest.mark.parametrize("minor", [11, 13])
def test_other_python_minors_rejected_before_execution(
    minor: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    for module, command in ((dev, "python"), (ci_gate, "release")):
        monkeypatch.setattr(sys, "argv", ["entry", command])
        monkeypatch.setattr(
            module,
            "sys",
            SimpleNamespace(version_info=(3, minor), stderr=sys.stderr, argv=sys.argv),
        )
        assert module.main() == 2
