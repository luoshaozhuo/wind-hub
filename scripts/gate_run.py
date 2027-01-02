"""单机候选分阶段执行。范围由独立审查者提供，程序不代填评审意见和发布授权。"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
from collections import Counter
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

from scripts import ci_gate as gate
from scripts import gate_capture, gate_nodes, gate_review

KEYS = sorted(f"{module}.{name}" for module, items in gate._REVIEWS.items() for name in items)


def make_plan(root: Path, source: str, mapping: dict[str, Any]) -> dict[str, Any]:
    """仅接受明确核对过的逐项 pytest 节点，不通过模糊路径推断业务覆盖。"""
    roles = {k: mapping[k].strip() for k in ("author", "reviewer", "runner")}
    if not all(roles.values()) or roles["author"].casefold() == roles["reviewer"].casefold():
        raise ValueError("independent review required")
    if set(mapping["nodes"]) != set(KEYS) or mapping["SOURCE_SHA"] != source:
        raise ValueError("wrong candidate or incomplete review scope")
    runs = {}
    for key in KEYS:
        nodes = mapping["nodes"][key]
        if not isinstance(nodes, list) or not nodes or len(nodes) != len(set(nodes)):
            raise ValueError("empty or duplicate review nodes " + key)
        for node in nodes:
            file, sep, name = node.partition("::")
            if (
                not sep
                or not name
                or not file.startswith("tests/")
                or not file.endswith(".py")
                or ".." in Path(file).parts
            ):
                raise ValueError("invalid review node " + key)
        runs[key] = {
            "command": shlex.join([sys.executable, "-m", "scripts.gate_pytest", *nodes]),
            "expected_nodes": nodes,
        }
    return {
        **roles,
        "SOURCE_SHA": source,
        "run_id": uuid4().hex,
        "evidence_root": str(root),
        "runs": runs,
    }


def capture(root: Path, plan: Path, sha: str) -> None:
    """从节点列表重建固定参数，绝不将计划文本交给 shell。"""
    scope = json.loads(plan.read_bytes())
    gate_review._binding(scope, root)
    mapping = {**scope, "nodes": {key: run["expected_nodes"] for key, run in scope["runs"].items()}}
    if make_plan(root, sha, mapping)["runs"] != scope["runs"]:
        raise ValueError("review command mismatch")
    for key in KEYS:
        if gate_capture.capture(root, plan, key, shlex.split(scope["runs"][key]["command"])):
            raise ValueError("review failed " + key)


def bind_receipt(root: Path, receipt: Path, sha: str) -> dict[str, str]:
    """从外部回执取双摘要，同时检查原件、运行身份及独立回读结果。"""
    if receipt.resolve().is_relative_to(root) or receipt.is_symlink():
        raise ValueError("external receipt required")
    record = json.loads(receipt.read_bytes())
    check = gate._original(receipt.parent, receipt.name + ".check")
    if (
        record["SOURCE_SHA"] != sha
        or record["production_authorized"] is not False
        or record["scope"] != "single-engine"
        or record["check_sha256"] != gate._digest(check)
    ):
        raise ValueError("invalid technical receipt")
    env = {k: record[k] for k in (gate_review.FIRST, gate_review.SECOND)}
    with patch.dict(os.environ, env):
        gate_review.verify(
            root,
            receipt.with_name(receipt.name + ".index"),
            receipt.with_name(receipt.name + ".modules"),
            receipt.with_name(receipt.name + ".recheck"),
        )
        if not gate._signed_run(root, sha):
            raise ValueError("unverified module evidence")
    return env


def finish(root: Path, sha: str, stages: dict[str, bool]) -> bool:
    """按最坏结果核账，未执行硬件独立列示。不签署生产授权。"""
    states = gate_nodes.reconcile(root / "nodes", sha)
    ok = (
        set(stages) == {"release", "soak", "performance", "system"}
        and all(v is True for v in stages.values())
        and not set(states.values()) - {"PASS", "HARDWARE_NOT_RUN"}
    )
    with (root / "nodes.tsv").open("x") as stream:
        for node, state in sorted(states.items()):
            print(state, node, sep="\t", file=stream)
    gate_review._write(
        root / "technical.json",
        {
            "SOURCE_SHA": sha,
            "stages": stages,
            "counts": dict(Counter(states.values())),
            "technical_pass": ok,
            "production_authorized": False,
        },
    )
    return ok


def complete(root: Path, receipt: Path, sha: str) -> bool:
    """独立签发后执行正式门禁。即使某一门未通过，也保留其余实测结果。"""
    with patch.dict(os.environ, bind_receipt(root, receipt, sha)):
        stages = {"release": gate.release_gate("all", root / "release")}
        for name in ("soak", "performance"):
            stages[name] = (
                gate.qualification_gate(
                    argparse.Namespace(gate=name, output=str(root / (name + ".xml")))
                )
                == "PASS"
            )
        stages["system"] = gate.system_gate("all", root / "modules.json")
        if gate._clean_revision() != sha or not gate._signed_run(root, sha):
            raise ValueError("candidate or evidence changed")
        return finish(root, sha, stages)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "capture", "finish"))
    parser.add_argument("root", type=Path)
    parser.add_argument("file", type=Path)
    parser.add_argument("--mapping", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    sha = gate._clean_revision()
    if (
        not __debug__
        or root.is_relative_to(gate.REPO_ROOT)
        or args.file.resolve().is_relative_to(root)
        or os.environ.get("WIND_GATE_SOURCE") != sha
        or Path(os.environ["WIND_GATE_NODES"]).resolve() != root / "nodes"
    ):
        parser.error("external root and matching source and ledger required")
    os.environ["WIND_HUB_QUALIFICATION"] = "1"
    if args.action == "plan":
        if not args.mapping:
            parser.error("provide independently reviewed --mapping")
        scope = make_plan(root, sha, json.loads(args.mapping.read_bytes()))
        root.mkdir(mode=0o700)
        (root / "nodes").mkdir(mode=0o700)
        gate_review._write(args.file, scope)
    elif args.action == "capture":
        capture(root, args.file, sha)
    else:
        return int(not complete(root, args.file, sha))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
