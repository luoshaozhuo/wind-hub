"""独立复核席使用 python -m scripts.gate_review，所有目录均在干净工作树外。

独立控制端指定固定、持久、仅复核人可写的 WIND_GATE_AUTHORITY 目录（仓库及证据外）。
预批新增 run_id（每轮 uuid4().hex）、evidence_root（本轮唯一绝对路径）。同一授权只签一次。
不得在重试时更换控制目录或清除已用记录。中断后只读检查，重跑重新预批。
系统阶段以只读方式访问同一受保护目录，复核成功前不得放行。
预批 plan.json 存在受保护目录，含 SOURCE_SHA、executor、reviewer、runner、approval
及 runs（29 个 模块.项名 → {command, expected_nodes}）。执行端在证据根提供每项
<模块.项名>.run.json，含 SOURCE_SHA、key、command、exit、output、report，路径相对根。
执行回执同时绑定 plan_sha256、output_sha256、report_sha256，按原始字节计算。
执行端用 python -m scripts.gate_capture --help 查看采集入口。
报告为冻结格式的单 testsuite，原始输出须由复核人逐项审阅。禁止执行包内命令。

复核席 attest ROOT --plan PLAN --receipt FIRST 生成四份评审清单、索引及外部回执。
受保护端只从 FIRST 取 sha256 设置 WIND_GATE_ATTESTATION_SHA256，保持至系统结束。
同一工作树、解释器及绝对路径，设置 WIND_GATE_SOURCE 和 WIND_GATE_NODES=ROOT/nodes。
依次运行 15 次 ci_gate.py module --part all --module NAME --record ROOT/modules.json，
deployment、web_server、web_admin 加 --review ROOT/NAME.json。复核席核实原始记录后
manifest ROOT --plan PLAN --receipt SECOND，受保护端从 SECOND 取 sha256 设置
WIND_GATE_MANIFEST_SHA256。执行 verify ROOT --first FIRST --second SECOND --receipt CHECK
独立留存比对回执。然后运行 ci_gate.py system --part all --modules-manifest
ROOT/modules.json、release --part all（唯一正式收集）、gate_nodes.py 节点对账。
身份、审批和只写权限须由外部受控渠道保障，回执文件本身不授予信任。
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
    """控制端负责目录权限。执行端不从待验包获取受信记录。"""
    authority = Path(os.environ["WIND_GATE_AUTHORITY"]).resolve(strict=True)
    if authority.is_relative_to(root) or authority.is_relative_to(gate.REPO_ROOT):
        raise ValueError("registry must be external")
    directory = authority / run_id
    if directory.is_symlink() or root.is_relative_to(directory):
        raise ValueError("invalid registry path")
    return directory


def _approved(record: dict[str, Any]) -> datetime:
    """只接受签发器写出的规范 UTC 时间。"""
    value = record.get("approved_at")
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
    # 所有采集原件核对后才占用本轮授权。并发竞争只能有一个成功者。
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
            "approval": {k: plan[k] for k in ("executor", "reviewer", "runner", "approval")},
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
        identities = {k: scope[k] for k in ("executor", "reviewer", "runner", "approval")}
        if (
            scope["SOURCE_SHA"] != sha
            or not all(isinstance(v, str) and v.strip() for v in identities.values())
            or scope["executor"].strip().casefold() == scope["reviewer"].strip().casefold()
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
                or _approved(first) >= now
            ):
                raise ValueError("invalid first authorization")
        approval = {
            **identities,
            "run_id": run_id,
            "evidence_root": str(root),
            "SOURCE_SHA": sha,
            "variable": name,
            "sha256": digest,
            "approved_at": now.isoformat(),
            "plan_sha256": hashlib.sha256(raw).hexdigest(),
            "attestation_sha256": digest if action == "attest" else os.environ[FIRST],
        }
        _write(registry / name, approval)
        _write(receipt, approval)


def verify(root: Path, first: Path, second: Path, receipt: Path) -> None:
    """外部授权与执行端环境逐字节核对，失败也独立留痕。"""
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
                stamp = _approved(authorization)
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
                    authorization[k] != index["approval"][k]
                    for k in ("executor", "reviewer", "runner", "approval")
                )
                or not authorization["reviewer"]
                or not authorization["approval"]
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
            proof = {key: gate._digest(gate._original(registry, key)) for key in (FIRST, SECOND)}
            marker = registry / "verified.json"
            if not marker.exists():
                _write(marker, proof)
            elif json.loads(gate._original(registry, marker.name).read_bytes()) != proof:
                raise ValueError("changed verification record")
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("action", choices=["attest", "manifest", "verify"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--first", type=Path)
    parser.add_argument("--second", type=Path)
    args = parser.parse_args()
    if args.action == "verify":
        if not args.first or not args.second:
            parser.error("verify requires --first and --second")
        verify(args.root, args.first, args.second, args.receipt)
    else:
        process(args.action, args.root, args.plan, args.receipt)
    print(f"{args.action}: OK")


if __name__ == "__main__":
    main()
