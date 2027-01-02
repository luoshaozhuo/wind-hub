"""单机软件独立审查，技术回执不授予生产发布权。

在干净工作树外新建 ROOT，设置 WIND_GATE_SOURCE 和 WIND_GATE_NODES=ROOT/nodes。
计划 JSON 放在 ROOT 外，字段 SOURCE_SHA、author、reviewer、runner、run_id（uuid4.hex）、
evidence_root（绝对路径）、runs（29 项 模块.项名 对应 command 和 expected_nodes）。
作者与审查者必须不同。独立审查者核验配置、原始日志和工况后执行
python -m scripts.gate_review batch ROOT --plan PLAN --receipt OUT
自动校验逐项 gate_capture 原件、登记模块、核对摘要，OUT 为新建的外部技术回执。
系统阶段从 OUT 提取两个摘要作为环境变量并使用 ROOT/modules.json。不得以本机回执
自证审查人身份，审查者的修复仍须另一方复查，最终发布须由项目负责人批准。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from scripts import ci_gate as gate

FIRST = "WIND_GATE_ATTESTATION_SHA256"
SECOND = "WIND_GATE_MANIFEST_SHA256"


def _write(path: Path, data: dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, sort_keys=True, indent=2)


def _binding(scope: dict[str, Any], root: Path) -> str:
    """授权绑定一次运行和固定工作路径，不能换目录复用采集结果。"""
    value = scope.get("run_id")
    if not isinstance(value, str) or scope.get("evidence_root") != str(root):
        raise ValueError("missing run identity or wrong evidence root")
    token = UUID(value)
    if token.version != 4 or value != token.hex:
        raise ValueError("require canonical random run id")
    return value


def _registry(root: Path, run_id: str) -> Path:
    """每个证据根只允许一套不可覆盖的机器回执。"""
    directory = root / ("review-" + run_id)
    if directory.is_symlink():
        raise ValueError("invalid receipt path")
    return directory


def _recorded(record: dict[str, Any]) -> datetime:
    """只接受签发器写出的规范 UTC 时间。"""
    value = record.get("recorded_at")
    if not isinstance(value, str):
        raise ValueError("missing approval time")
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo != UTC or stamp.isoformat() != value or stamp > datetime.now(UTC):
        raise ValueError("invalid approval time")
    return stamp


def _index(root: Path, sha: str, plan: dict[str, Any], plan_digest: str) -> str:
    runs = {}
    seen: set[str] = set()
    reviews = {}
    for module, items in gate._REVIEWS.items():
        review: dict[str, Any] = {"SOURCE_SHA": sha, "module": module}
        for item in sorted(items):
            key = f"{module}.{item}"
            approved = plan["runs"][key]
            run = gate._original(root, key + ".run.json").read_bytes()
            actual = json.loads(run)
            report = gate._original(root, actual["report"])
            output = gate._original(root, actual["output"])
            suite = ET.parse(report).getroot()
            command = approved["command"]
            nodes = [row[2] for row in gate._stage_nodes(report)]
            digest, log = gate._digest(report), gate._digest(output)
            if (
                actual["plan_sha256"] != plan_digest
                or actual.get("run_id") != plan["run_id"]
                or actual.get("evidence_root") != str(root)
                or actual["output_sha256"] != log
                or actual["report_sha256"] != digest
                or actual["SOURCE_SHA"] != sha
                or actual["key"] != key
                or type(actual["exit"]) is not int
                or actual["exit"] != 0
                or not isinstance(command, str)
                or not command.strip()
                or actual["command"] != command
                or suite.get("command") != command
                or suite.tag != "testsuite"
                or suite.get("name") != key
                or suite.get("source") != sha
                or len(suite.findall("testcase")) != len(nodes)
                or not nodes
                or nodes != approved["expected_nodes"]
                or len(nodes) != len(set(nodes))
                or gate.verdict_from_junit(report)[0] != "PASS"
                or not output.read_bytes().strip()
                or digest == log
                or seen.intersection((digest, log))
            ):
                raise ValueError(f"unapproved execution or reused original: {key}")
            seen.update((digest, log))
            review[item] = {
                "result": "PASS",
                "command": command,
                "nodes": nodes,
                "evidence": str(report.relative_to(root)),
                "sha256": digest,
            }
            runs[key] = {
                "command": command,
                "expected_nodes": approved["expected_nodes"],
                "executed_nodes": nodes,
                "report_sha256": digest,
                "output": str(output.relative_to(root)),
                "output_sha256": log,
                "exit": actual["exit"],
                "run_sha256": hashlib.sha256(run).hexdigest(),
            }
        reviews[module] = review
    if set(plan["runs"]) != set(runs):
        raise ValueError("unexpected scope")
    # 所有采集原件核对后才占用本轮标识。并发竞争只能有一个成功者。
    _registry(root, plan["run_id"]).mkdir(mode=0o700)
    for module, review in reviews.items():
        _write(root / f"{module}.json", review)
    index = root / "attestation.json"
    _write(
        index,
        {
            "SOURCE_SHA": sha,
            "runs": runs,
            "run_id": plan["run_id"],
            "evidence_root": str(root),
            "plan_sha256": plan_digest,
            "identities": {k: plan[k] for k in ("author", "reviewer", "runner")},
            "reviews": {m: gate._digest(root / f"{m}.json") for m in reviews},
        },
    )
    return gate._digest(index)


def _check_reviews(root: Path, sha: str) -> None:
    for module in gate._REVIEWS:
        path = gate._original(root, f"{module}.json")
        if gate._review_result(module, path, sha) != "PASS":
            raise ValueError(f"unverified review: {module}")


def process(action: str, root: Path, plan: Path | None, receipt: Path | None) -> None:
    """复核命令不接受待验目录传入任何期望摘要。"""
    sha = gate._clean_revision()
    root = root.resolve(strict=True)
    if root.is_relative_to(gate.REPO_ROOT) or os.environ.get("WIND_GATE_SOURCE") != sha:
        raise ValueError("require external evidence and a matching clean candidate")
    if action != "verify":
        if (
            not plan
            or not receipt
            or any(p.resolve().is_relative_to(root) for p in (plan, receipt))
        ):
            raise ValueError("independent plan and receipt paths required")
        raw = plan.read_bytes()
        scope = json.loads(raw)
        run_id = _binding(scope, root)
        registry = _registry(root, run_id)
        identities = {k: scope[k] for k in ("author", "reviewer", "runner")}
        if (
            scope["SOURCE_SHA"] != sha
            or not all(isinstance(v, str) and v.strip() for v in identities.values())
            or scope["author"].strip().casefold() == scope["reviewer"].strip().casefold()
        ):
            raise ValueError("invalid approval or reviewer")
        if receipt.exists():
            raise FileExistsError(receipt)
    if action == "attest":
        digest = _index(root, sha, scope, hashlib.sha256(raw).hexdigest())
        name = FIRST
    else:
        if Path(os.environ["WIND_GATE_NODES"]).resolve() != root / "nodes":
            raise ValueError("wrong node ledger")
        _check_reviews(root, sha)
        manifest = gate._original(root, "modules.json")
        payload = manifest.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        name = SECOND
        if action == "verify" and digest != os.environ.get(SECOND):
            raise ValueError("missing or mismatched independent manifest digest")
        data = json.loads(payload)
        if not gate._modules_accepted(data, sha, root) or manifest.read_bytes() != payload:
            raise ValueError("module replay failed")
        if action == "manifest":
            index = json.loads(gate._original(root, "attestation.json").read_bytes())
            if index["plan_sha256"] != hashlib.sha256(raw).hexdigest():
                raise ValueError("approval changed")
            runs = index["runs"]
            if scope["runs"] != {
                k: {"command": v["command"], "expected_nodes": v["expected_nodes"]}
                for k, v in runs.items()
            }:
                raise ValueError("approved scope changed")
    if sha != gate._clean_revision():
        raise ValueError("candidate changed")
    if action != "verify" and receipt:
        now = datetime.now(UTC)
        if action == "manifest":
            first = json.loads(gate._original(registry, FIRST).read_bytes())
            if (
                first["sha256"] != os.environ[FIRST]
                or first["plan_sha256"] != hashlib.sha256(raw).hexdigest()
                or _recorded(first) >= now
            ):
                raise ValueError("invalid first authorization")
        approval = {
            **identities,
            "run_id": run_id,
            "evidence_root": str(root),
            "SOURCE_SHA": sha,
            "variable": name,
            "sha256": digest,
            "recorded_at": now.isoformat(),
            "plan_sha256": hashlib.sha256(raw).hexdigest(),
            "attestation_sha256": digest if action == "attest" else os.environ[FIRST],
        }
        _write(registry / name, approval)
        _write(receipt, approval)


def verify(root: Path, first: Path, second: Path, receipt: Path) -> None:
    """技术回执与执行环境逐字节核对，失败也独立留痕。"""
    root = root.resolve(strict=True)
    if any(path.resolve().is_relative_to(root) for path in (first, second, receipt)):
        raise ValueError("use protected receipt paths outside evidence")
    sha = gate._clean_revision()
    checks: list[dict[str, Any]] = []
    status = "PASS"
    try:
        index = json.loads(gate._original(root, "attestation.json").read_bytes())
        run_id = _binding(index, root)
        registry = _registry(root, run_id)
        previous = None
        for variable, path, target in (
            (FIRST, first, "attestation.json"),
            (SECOND, second, "modules.json"),
        ):
            expected = os.environ.get(variable)
            actual = gate._digest(gate._original(root, target))
            raw = path.read_bytes() if path.is_file() else b""
            authorization = json.loads(raw) if raw else {}
            if authorization:
                stamp = _recorded(authorization)
                if previous is not None and stamp <= previous:
                    raise ValueError("reversed approval order")
                previous = stamp
                if (
                    _binding(authorization, root) != run_id
                    or gate._original(registry, variable).read_bytes() != raw
                ):
                    raise ValueError("authorization differs from protected original")
            if not expected or not authorization:
                result = "BLOCKED"
            elif (
                authorization["SOURCE_SHA"] != sha
                or authorization["variable"] != variable
                or authorization["sha256"] != expected
                or actual != expected
                or (
                    os.environ.get(FIRST)
                    and authorization["attestation_sha256"] != os.environ[FIRST]
                )
                or authorization["plan_sha256"] != index["plan_sha256"]
                or any(
                    authorization[k] != index["identities"][k]
                    for k in ("author", "reviewer", "runner")
                )
                or not authorization["reviewer"]
            ):
                result = "FAIL"
            else:
                result = "PASS"
            checks.append(
                {
                    "source": str(path.resolve()),
                    "authorization": authorization,
                    "expected": expected,
                    "actual": actual,
                    "result": result,
                }
            )
            if result == "FAIL" or status == "PASS":
                status = result
        if status == "PASS":
            if (
                checks[0]["authorization"]["plan_sha256"]
                != checks[1]["authorization"]["plan_sha256"]
            ):
                raise ValueError("different approvals")
            process("verify", root, None, None)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        status = "FAIL"
        raise
    finally:
        _write(
            receipt,
            {
                "SOURCE_SHA": sha,
                "checks": checks,
                "result": status,
                "verified_at": datetime.now(UTC).isoformat(),
            },
        )
    if status != "PASS":
        raise ValueError(f"independent verification: {status}")
    proof = {key: gate._digest(gate._original(registry, key)) for key in (FIRST, SECOND)}
    marker = registry / "verified.json"
    if not marker.exists():
        _write(marker, proof)
    elif json.loads(gate._original(registry, marker.name).read_bytes()) != proof:
        raise ValueError("changed verification record")


def batch(root: Path, plan: Path, receipt: Path) -> None:
    """一次完成审查原件与模块执行核验，失败保留中间文件。"""
    root = root.resolve(strict=True)
    if receipt.exists() or receipt.is_symlink() or receipt.resolve().is_relative_to(root):
        raise ValueError("require fresh external receipt")
    if Path(os.environ["WIND_GATE_NODES"]).resolve() != root / "nodes":
        raise ValueError("wrong node ledger")
    first = receipt.with_name(receipt.name + ".index")
    second = receipt.with_name(receipt.name + ".modules")
    check = receipt.with_name(receipt.name + ".check")
    saved = {key: os.environ.get(key) for key in (FIRST, SECOND)}
    try:
        process("attest", root, plan, first)
        os.environ[FIRST] = json.loads(first.read_bytes())["sha256"]
        if not gate.module_gate("all", "all", root / "modules.json"):
            raise ValueError("module gate failed")
        process("manifest", root, plan, second)
        os.environ[SECOND] = json.loads(second.read_bytes())["sha256"]
        verify(root, first, second, check)
        sha = gate._clean_revision()
        if not gate._signed_run(root, sha):
            raise ValueError("changed review evidence")
        _write(
            receipt,
            {
                "SOURCE_SHA": sha,
                "scope": "single-engine",
                "production_authorized": False,
                FIRST: os.environ[FIRST],
                SECOND: os.environ[SECOND],
                "check_sha256": gate._digest(check),
            },
        )
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("action", choices=["batch", "attest", "manifest", "verify"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--first", type=Path)
    parser.add_argument("--second", type=Path)
    args = parser.parse_args()
    os.environ["WIND_HUB_QUALIFICATION"] = "1"
    if args.action == "batch":
        if not args.plan:
            parser.error("batch requires --plan")
        batch(args.root, args.plan, args.receipt)
    elif args.action == "verify":
        if not args.first or not args.second:
            parser.error("verify requires --first and --second")
        verify(args.root, args.first, args.second, args.receipt)
    else:
        process(args.action, args.root, args.plan, args.receipt)
    print(f"{args.action}: OK")


if __name__ == "__main__":
    main()
