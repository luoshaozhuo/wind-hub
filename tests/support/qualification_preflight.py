"""集中列出候选验收缺少的输入。只读检查不代替签发、业务实测或授权。"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from tests.cross_module.requirements import REQUIRED_ROLES, segment_issues

_INT_SCOPES = {f"int-{tc.split('-')[2]}": tc for tc in REQUIRED_ROLES}


def manifest_issues(name: str, sha: str, *, segment: str | None = None) -> list[str]:
    """按当前检出版本检查清单，绝不打印清单值或凭据。"""
    location = os.environ.get(name)
    if not location:
        return [name]
    source = Path(location)
    if source.is_symlink() or not source.is_file():
        return [f"{name}: regular file required"]
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [f"{name}: unreadable JSON"]
    if not isinstance(data, dict) or data.get("isolated") is not True:
        return [f"{name}: missing isolation"]
    errors = []
    if data.get("source_sha") != sha:
        errors.append(f"{name}: source SHA mismatch")
    if name.startswith("WIND_HUB_INT_"):
        selected = (segment,) if segment else tuple(REQUIRED_ROLES)
        errors.extend(segment_issues(data.get("roles"), data.get("segments"), selected))
    return errors


def mount_issues() -> list[str]:
    """写入 hosts 前检查当前命名空间。不能证明隔离时禁止挂载。"""
    try:
        current = Path("/proc/self/ns/mnt")
        if current.samefile("/proc/1/ns/mnt"):
            return ["private mount namespace required"]
        mounts = Path("/proc/self/mountinfo").read_text().splitlines()
    except OSError:
        return ["cannot verify private mount namespace"]
    if not mounts or any(" shared:" in line.split(" - ", 1)[0] for line in mounts):
        return ["private mount propagation required"]
    return []


def _dynamic_issues(prefix: str, profile: str) -> list[str]:
    from tests.support.qualification_inputs import read_input
    from tests.support.qualification_prepare import expand, validate_limits

    key = prefix + "_" + profile.upper()
    try:
        if profile == "deployment_modes":
            from tests.e2e.test_deployment_modes import _check_projects

            key += "_DRAFT"
            if not os.getenv(key):
                return [key + " required"]
            obj = read_input(Path(os.environ[key]))
            _check_projects(obj["run_id"], obj["deployment_modes"])
            return []
        section = {
            "control_matrix": "control_cases",
            "scenario_matrix": "scenarios",
            "control_safety": "control_safety",
            "soak": "fleet_limits",
            "capacity": "fleet_limits",
        }.get(profile)
        if section:
            key = prefix + "_" + section.upper()
            if not os.getenv(key):
                return [key + " required"]
            path = Path(os.environ[key])
            if path.is_symlink() or not path.is_file():
                return [key + " requires regular file"]
            obj = json.loads(path.read_bytes())
            if section == "fleet_limits":
                validate_limits(obj)
            else:
                expand(section, obj)
    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        AssertionError,
        IndexError,
        AttributeError,
        OverflowError,
    ):
        return [key + " invalid or incomplete"]
    return []


def _system_issues(scope: str, sha: str) -> list[str]:
    issues: list[str] = []
    if scope in {"all", "system", "d12"} and os.getenv("WIND_HUB_E2E_FLEET_LIMITS"):
        issues.append("replace WIND_HUB_E2E_FLEET_LIMITS with WIND_HUB_D12_FLEET_LIMITS")
    for suite in ("int", "d12"):
        if scope not in ("all", "system", suite) and not (suite == "int" and scope in _INT_SCOPES):
            continue
        prefix = f"WIND_HUB_{suite.upper()}"
        if os.environ.get(f"{prefix}_MANIFEST"):
            issues.extend(
                manifest_issues(f"{prefix}_MANIFEST", sha, segment=_INT_SCOPES.get(scope))
            )
        elif not os.environ.get(f"{prefix}_DRAFT") and scope not in {"int-001", "int-003"}:
            profiles = (
                ("control",)
                if suite == "int"
                else (
                    "business_fault",
                    "capacity",
                    "control_matrix",
                    "control_safety",
                    "dcems_control",
                    "deployment_modes",
                    "full_chain_fault",
                    "scenario_matrix",
                    "soak",
                    "three_exit",
                )
            )
            for profile in profiles:
                specific = f"{prefix}_{profile.upper()}"
                if os.getenv(specific + "_MANIFEST"):
                    issues.extend(
                        manifest_issues(specific + "_MANIFEST", sha, segment=_INT_SCOPES.get(scope))
                    )
                elif profile == "deployment_modes":
                    issues.extend(_dynamic_issues(prefix, profile))
                elif os.getenv(specific + "_DRAFT"):
                    from tests.support.qualification_inputs import read_input

                    try:
                        read_input(Path(os.environ[specific + "_DRAFT"]))
                    except (OSError, ValueError):
                        issues.append(specific + "_DRAFT invalid")
                else:
                    issues.extend(_dynamic_issues(prefix, profile))
                    import pytest

                    from tests.support.qualification_vendor import PROFILES, vendor_project

                    if profile in PROFILES:
                        try:
                            vendor_project(suite, profile)
                        except pytest.fail.Exception as error:
                            issues.append(f"{suite}/{profile}: external deployment required")
                            issues.append(str(error).removeprefix("BLOCKED: "))
                    else:
                        issues.append(f"{suite}/{profile}: external deployment required")
        key = f"{prefix}_EVIDENCE_DIR"
        root = os.environ.get(key, "")
        if not root:
            continue
        path = Path(root)
        if (
            not root.startswith(f"/tmp/windhub-{suite}-evidence-")
            or path.parent != Path("/tmp")
            or path.is_symlink()
            or (path.exists() and (not path.is_dir() or any(path.iterdir())))
        ):
            issues.append(f"{key} requires a fresh isolated /tmp path")
    return issues


def _wide_issues() -> list[str]:
    issues: list[str] = []
    if not any(
        os.environ.get("WIND_HUB_TEST_TDENGINE_" + k) for k in ("ENDPOINT", "PASSWORD", "CONTAINER")
    ):
        return []
    for suffix in (
        "ENDPOINT",
        "PASSWORD",
        "CONTAINER",
        "WIDE_PROBE",
        "WIDE_RESTART",
        "WIDE_CAPACITY",
    ):
        key = "WIND_HUB_TEST_TDENGINE_" + suffix
        if not os.environ.get(key) or (suffix.startswith("WIDE_") and os.environ[key] != "1"):
            issues.append(key)
    return issues


def input_issues(scope: str, sha: str) -> list[str]:
    """按实际夹具划分供给。P3 使用 R5 自建栈，宽表探针单独使用外部实例。"""
    issues: list[str] = []
    tools = ["docker"]
    if scope in ("all", "recovery", "p3"):
        tools.extend(("mount", "umount"))
        from tests.support.qualification_storage import meta_directory, private_command

        if not private_command():
            issues.extend(mount_issues())
        archive = Path(os.getenv("WIND_TEST_ARCHIVE_ROOT", str(Path.home() / "wind-hub-testdata")))
        try:
            destination = archive if archive.exists() else archive.parent
            if meta_directory(destination).stat().st_dev == destination.stat().st_dev:
                issues.append("verify independent archive filesystem under ~/wind-hub-testdata")
        except OSError:
            issues.append("cannot verify archive filesystem")
    if scope in ("all", "recovery"):
        tools.append("taosdump")
    for tool in tools:
        if not shutil.which(tool):
            issues.append(f"missing tool: {tool}")
    if shutil.which("docker"):
        for command in (["docker", "info"], ["docker", "compose", "version"]):
            try:
                subprocess.run(command, capture_output=True, check=True, timeout=15)
            except (OSError, subprocess.SubprocessError):
                issues.append("unavailable: " + " ".join(command))
    if scope in ("all", "system", "int", "d12", *_INT_SCOPES):
        issues.extend(_system_issues(scope, sha))
    if scope in ("all", "wide"):
        issues.extend(_wide_issues())
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scope",
        choices=("all", "compose", "recovery", "p3", "wide", "system", "int", "d12", *_INT_SCOPES),
        default="all",
    )
    scope = parser.parse_args().scope
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, timeout=10).strip()
    print(f"SOURCE_SHA={sha}")
    print(f"INPUT_SCOPE={scope}")
    issues = input_issues(scope, sha)
    if subprocess.check_output(["git", "status", "--porcelain"], timeout=10):
        issues.append("dirty worktree")
    for issue in issues:
        print(f"BLOCKED: {issue}")
    print("INPUT_CHECK=" + ("BLOCKED" if issues else "PRESENT"))
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
