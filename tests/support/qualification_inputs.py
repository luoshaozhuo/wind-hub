"""按模块确定最小运行范围。缺少外部资源不得阻断其他工程。"""

from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

SECTIONS = {
    "test_scenario_matrix": "scenarios",
    "test_control_matrix": "control_cases",
    "test_control_safety": "control_safety",
    "test_capacity": "capacity",
    "test_soak": "soak",
    "test_deployment_modes": "deployment_modes",
    "test_storage_levels": "storage_levels",
    "test_storage_quality": "storage_quality_cases",
    "test_business_fault": "recovery",
    "test_full_chain_fault": "recovery",
}
LOCAL = {
    "test_recovery",
    "test_storage_operations",
    "test_storage_levels",
    "test_energy_manager_loop",
    "test_storage_quality",
}


def profile_for(suite: str, module: str) -> str:
    if suite == "int":
        return {
            "test_common_real": "common",
            "test_xmod_tc_001_003_real": "data",
            "test_xmod_fault_recovery_real": "data",
            "test_xmod_tc_004_real": "control",
        }[module]
    if module in {"test_recovery", "test_storage_operations"}:
        return "storage"
    return module.removeprefix("test_")


def read_input(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("qualification input must be a regular file")
    obj = json.loads(path.read_bytes())
    if not isinstance(obj, dict) or obj.get("isolated") is not True:
        raise ValueError("isolated qualification object required")
    return obj


@contextmanager
def inputs(suite: str, module: str, count: int = 0) -> Iterator[dict[str, Any]]:
    """显式清单只读复验。自动供给在已由本次运行建立的隔离环境内签发。"""
    from tests.support.qualification_stack import provision
    from tests.support.qualification_vendor import PROFILES

    profile = profile_for(suite, module)
    prefix = "WIND_HUB_" + suite.upper() + "_"
    with pytest.MonkeyPatch.context() as env:
        key = prefix + "EVIDENCE_DIR"
        root = os.environ.get(key)
        if not root:
            root = tempfile.mkdtemp(prefix=f"windhub-{suite}-evidence-", dir="/tmp")
            env.setenv(key, root)
        path = Path(root)
        if (
            path.parent != Path("/tmp")
            or not path.name.startswith(f"windhub-{suite}-evidence-")
            or path.is_symlink()
        ):
            raise ValueError("invalid evidence root")
        path.mkdir(mode=0o700, exist_ok=True)
        if path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o022:
            raise ValueError("unsafe evidence directory permissions")
        path = Path(tempfile.mkdtemp(prefix=module + "-", dir=path))
        env.setenv(key, str(path))
        print(f"{key}={path}", flush=True)

        def record(data: dict[str, Any]) -> dict[str, Any]:
            run = data["run_id"]
            if not isinstance(run, str) or not re.fullmatch(suite + r"-[a-z0-9-]{12,}", run):
                raise ValueError("invalid execution identity")
            summary = {k: data[k] for k in ("source_sha", "run_id")}
            roles = (
                data["roles"]
                if suite == "int"
                else {
                    **data.get("services", {}),
                    **{k: v for k, v in data.items() if isinstance(v, dict) and "container" in v},
                }
            )
            summary["roles"] = {
                k: {
                    n: entry[n]
                    for n in ("container", "image_id", "project", "service_id")
                    if n in entry
                }
                for k, entry in roles.items()
            }
            summary["config_hash"] = data.get("config_hash") or data.get("configuration", {}).get(
                "expected_config_hash"
            )
            with (path / f"{run}-{module}-{secrets.token_hex(5)}.json").open("x") as target:
                json.dump(summary, target, indent=2)
            return data

        selected = os.environ.get(prefix + profile.upper() + "_MANIFEST") or os.environ.get(
            prefix + "MANIFEST"
        )
        draft = os.environ.get(prefix + profile.upper() + "_DRAFT") or os.environ.get(
            prefix + "DRAFT"
        )
        if profile == "deployment_modes" and (selected or draft):
            from tests.e2e.test_deployment_modes import attest_modes

            yield record(attest_modes(read_input(Path(selected or draft or ""))))
        elif selected:
            yield record(read_input(Path(selected)))
        elif draft:
            obj = read_input(Path(draft))
            if suite == "int":
                from tests.cross_module.attest_manifest import attest

                data = attest(obj, data_only=profile == "data", common_only=profile == "common")
            else:
                from tests.e2e.attest_manifest import attest as attest_d12

                data = attest_d12(obj, module=module)
            yield record(data)
        elif module in LOCAL or profile in PROFILES or profile in {"common", "data"}:
            with provision(suite, profile, count) as supplied:
                yield record(supplied)
        else:
            pytest.fail(
                f"BLOCKED: single-engine deployment requires {prefix}{profile.upper()}_DRAFT",
                pytrace=False,
            )
