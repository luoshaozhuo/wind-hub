"""使用独立临时仓库验证真实 pytest 事件和拒绝路径。"""

import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from scripts import ci_gate

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.parametrize(
    ("statement", "verdict"),
    [
        ("assert True", "PASS"),
        ("assert False", "FAIL"),
        ("pytest.skip()", "FAIL"),
        ("pytest.xfail()", "FAIL"),
        ("request.addfinalizer(lambda: 1 / 0)", "FAIL"),
    ],
)
def test_capture_real_events(tmp_path: Path, statement: str, verdict: str) -> None:
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "tests").mkdir()
    for name in ("ci_gate.py", "gate_pytest.py"):
        shutil.copy(ci_gate.REPO_ROOT / "scripts" / name, repo / "scripts")
    (repo / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    (repo / "tests/test_probe.py").write_text(
        f"import pytest\ndef test_probe(request): {statement}\n"
    )
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "WIND_GATE_", "PYTEST_", "PYTHONPATH"))
    }
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True).strip()

    git("init", "-q")
    git("add", ".")
    git("-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit", "-qm", "probe")
    key = "architecture.ARCH-01"
    node = "tests/test_probe.py::test_probe"
    report = tmp_path / f"{key}.xml"
    env.update(
        WIND_GATE_KEY=key,
        WIND_GATE_REPORT=str(report),
        WIND_GATE_SOURCE=git("rev-parse", "HEAD"),
        WIND_GATE_COMMAND="probe",
    )
    command = [sys.executable, "-m", "scripts.gate_pytest", node]
    result = subprocess.run(command, cwd=repo, env=env, check=False, timeout=30)
    assert (result.returncode == 0) == (verdict == "PASS")
    suite = ET.parse(report).getroot()
    assert suite.get("source") == env["WIND_GATE_SOURCE"]
    assert [case.get("name") for case in suite.findall("testcase")] == [node]
    assert (ci_gate.verdict_from_junit(report)[0] == "PASS") == (verdict == "PASS")
    original = report.read_bytes()
    assert subprocess.run(command, cwd=repo, env=env, check=False, timeout=30).returncode != 0
    assert report.read_bytes() == original


def test_web_server_builds_before_real_adapter() -> None:
    assert ci_gate._plan("web_server")["adapter"] == [
        ["npm", "run", "build"],
        ["npm", "run", "test:e2e:real"],
    ]
