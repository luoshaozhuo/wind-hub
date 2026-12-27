"""按上轮实测范围执行模块回归。仅供工程诊断，不生成正式签署或放行记录。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from scripts import ci_gate as gate

# 通过服务接口、设备、运行时加载等间接影响本模块的变化也要计算在内。
_CONSUMERS = {
    "collector": {"sink_service", "contracts", "industrial_gateway"},
    "commander": {"industrial_gateway", "data_generator", "energy_manager", "contracts"},
    "sink_service": {
        "storage_service",
        "industrial_gateway",
        "energy_evaluator",
        "energy_manager",
        "contracts",
    },
    "storage_service": {"sink_service", "energy_evaluator", "contracts", "web_server"},
    "industrial_gateway": {
        "data_generator",
        "commander",
        "sink_service",
        "energy_manager",
        "collector",
        "contracts",
    },
    "data_generator": {"industrial_gateway", "energy_manager", "energy_evaluator", "contracts"},
    "energy_manager": {
        "commander",
        "industrial_gateway",
        "energy_evaluator",
        "contracts",
        "web_server",
    },
    "energy_evaluator": {"contracts", "web_server"},
    "cli": {"deployment", "commander", "configuration_service", "contracts"},
    "web_admin": {"web_server"},
    "web_server": {"web_admin", "contracts"},
}


def affected(paths: list[str]) -> set[str]:
    """未知输入保守全选。测试共享件与协议、数据库、工具链统一失效。"""
    selected: set[str] = set()
    for path in paths:
        if path.startswith("docs/audit/") or path == "README.md":
            continue
        prefix, _, rest = path.partition("/")
        name, _, suffix = rest.partition("/")
        if prefix == "src" and name in _CONSUMERS and suffix:
            selected.update({name, *_CONSUMERS[name]})
        elif prefix == "tests" and name in gate.MODULE_SUITES and suffix:
            if name == "contracts" or not Path(path).name.startswith("test_"):
                return set(gate.MODULE_SUITES)
            selected.add(name)
            if name == "cli" and suffix.startswith("deployment/"):
                selected.add("deployment")
        elif path.startswith("tests/scripts/deployment/test_"):
            selected.add("deployment")
        elif path.startswith(("tests/cross_module/test_", "tests/e2e/test_")):
            # 系统用例由系统门禁独立选择，若被模块用例直接导入则补测消费者。
            if path == "tests/e2e/test_three_exit.py":
                selected.add("storage_service")
        elif path.startswith("tests/e2e/web/"):
            selected.update({"web_server", "web_admin"})
        else:
            return set(gate.MODULE_SUITES)
    return selected


def changes(base: str, head: str) -> list[str]:
    """按两个不可变 Git 对象比较，改名按删除和新增两端计算。"""
    if not re.fullmatch("[0-9a-f]{40}", base):
        raise ValueError("invalid regression source")
    command = ["git", "-C", str(gate.REPO_ROOT)]
    subprocess.run([*command, "merge-base", "--is-ancestor", base, head], check=True)
    raw = subprocess.check_output(
        [*command, "diff", "--name-only", "--no-renames", "-z", base, head]
    )
    return [os.fsdecode(p) for p in raw.split(b"\0") if p]


def _origin_ok(path: Path, directory: Path) -> bool:
    ref = json.loads(path.read_bytes())
    owner = (directory / ref["owner"]).resolve()
    return owner.parent == directory and gate._digest(gate._original(owner, ref["log"])) == str(
        ref["sha256"]
    )


def prior_results(
    previous: Path, digest: str, environment: str, head: str
) -> dict[str, dict[str, str]]:
    """原件不可核验就重跑，不根据模块名或旧的 PASS 字样跳测。"""
    raw = previous.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("regression report digest mismatch")
    data = json.loads(raw)
    if "modules" not in data:
        # 正式模块清单只能单向提供诊断基线。诊断结果永远不能生成正式回执。
        modules = {}
        for name, entry in data.items():
            if (
                name not in gate.MODULE_SUITES
                or entry.get("environment") != environment
                or entry.get("MODULE_ACCEPTANCE") != "YES"
                or any(entry.get(k) != "PASS" for k in gate._KEYS.values())
            ):
                continue
            directory = previous.resolve().parent
            root = (directory / entry["bundle"]).resolve()
            if root.parent != directory or not root.is_dir():
                continue
            modules[name] = {
                "status": "PASS",
                "source": entry["SOURCE_SHA"],
                "bundle": str(root),
                "digest": entry["digest"],
            }
        data = {"modules": modules, "environment": environment}
    if data["environment"] != environment or not environment:
        return {}
    keep = {}
    checked: dict[str, set[str]] = {}
    for name, item in data["modules"].items():
        if item["status"] not in {"PASS", "REUSED"} or name not in gate.MODULE_SUITES:
            continue
        source = item["source"]
        if source not in checked:
            checked[source] = affected(changes(source, head))
        if name in checked[source]:
            continue
        bundle = Path(item["bundle"])
        try:
            if (
                not bundle.is_dir()
                or not any(bundle.iterdir())
                or gate._bundle(bundle) != item["digest"]
                or not all(_origin_ok(path, bundle.parent) for path in bundle.glob("*.origin.json"))
            ):
                continue
        except (OSError, ValueError):
            continue
        keep[name] = {**item, "status": "REUSED"}
    return keep


def run(output: Path, environment: Path | None, previous: Path | None, digest: str) -> bool:
    if output.resolve().is_relative_to(gate.REPO_ROOT) or os.getenv("WIND_GATE_NODES"):
        raise ValueError("use a separate diagnostic directory and no formal ledger")
    source = gate._clean_revision()
    identity = gate._digest(environment) if environment and environment.stat().st_size else ""
    keep = {}
    if previous:
        try:
            keep = prior_results(previous, digest, identity, source)
        except (
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            OSError,
            subprocess.CalledProcessError,
        ) as exc:
            print(f"Cannot verify previous evidence, running all modules: {exc}", file=sys.stderr)
    output.mkdir(parents=True, exist_ok=False)
    results = {}
    for name in gate.MODULE_SUITES:
        if name in keep:
            print(f"REUSED {name} {keep[name]['source']}")
            results[name] = keep[name]
            continue
        root = output.resolve() / name
        root.mkdir()
        plan = gate._plan(name)
        checks = [
            gate._stage(root, name, source, k, plan[k], execute=True) for k in ("tests", "adapter")
        ]
        results[name] = {
            "status": "PASS" if checks == ["PASS", "PASS"] else "FAIL",
            "source": source,
            "bundle": str(root),
            "digest": gate._bundle(root),
        }
    if source != gate._clean_revision() or (
        identity and environment and identity != gate._digest(environment)
    ):
        raise ValueError("regression inputs changed")
    report = output / "regression.json"
    with report.open("x") as stream:
        json.dump(
            {"candidate": source, "environment": identity, "modules": results}, stream, indent=2
        )
    print("DIAGNOSTIC_ONLY", report, gate._digest(report))
    return all(entry["status"] in {"PASS", "REUSED"} for entry in results.values())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--environment", type=Path, help="稳定的运行环境、镜像、服务、夹具和测试参数清单"
    )
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--sha256", default="", help="从上轮单独留存的诊断摘要")
    args = parser.parse_args()
    return int(not run(args.output, args.environment, args.previous, args.sha256))


if __name__ == "__main__":
    raise SystemExit(main())
