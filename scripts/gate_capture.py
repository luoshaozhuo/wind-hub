"""执行端逐项采集，复核端另用 gate_review 独立封存。

python -m scripts.gate_capture ROOT PLAN MODULE.ITEM -- PROGRAM ARG ...
PLAN 是固定节点和命令的执行范围文件。command 为 shlex.join(argv)，不执行计划文件内的命令。
实际工具须把单项原始 JUnit 写至 WIND_GATE_REPORT，testsuite 的 name、source、command
对应 WIND_GATE_KEY、WIND_GATE_SOURCE、WIND_GATE_COMMAND。原始日志和退出码自动留存。
失败不覆盖，也不推导任何授权摘要。所有运行原件需独立审阅。
"""

import argparse
import hashlib
import json
import os
import shlex
import subprocess
from pathlib import Path

from scripts import ci_gate as gate
from scripts.gate_review import FIRST, SECOND, _binding, _write


def capture(root: Path, plan: Path, key: str, argv: list[str]) -> int:
    sha = gate._clean_revision()
    root = root.resolve(strict=True)
    if (
        not argv
        or not root.is_dir()
        or root.is_relative_to(gate.REPO_ROOT)
        or plan.resolve().is_relative_to(root)
        or os.environ.get("WIND_GATE_SOURCE") != sha
        or key not in {f"{m}.{item}" for m, items in gate._REVIEWS.items() for item in items}
    ):
        raise ValueError("invalid execution scope")
    raw = plan.read_bytes()
    scope = json.loads(raw)
    run_id = _binding(scope, root)
    command = shlex.join(argv)
    approved = scope["runs"][key]
    if (
        scope["SOURCE_SHA"] != sha
        or approved["command"] != command
        or not approved["expected_nodes"]
        or scope["reviewer"].strip().casefold() == scope["author"].strip().casefold()
    ):
        raise ValueError("execution outside approved plan")
    report = root / f"{key}.xml"
    output = root / f"{key}.log"
    receipt = root / f"{key}.run.json"
    if any(
        p.exists() or p.is_symlink() for p in (report, output, receipt, root / "attestation.json")
    ):
        raise FileExistsError("preserve first execution and use a new evidence root")
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in {FIRST, SECOND, "WIND_GATE_NODE_FILE", "WIND_GATE_AUTHORITY"}
    }
    env.update(
        WIND_GATE_RUN_ID=run_id,
        WIND_GATE_KEY=key,
        WIND_GATE_COMMAND=command,
        WIND_GATE_REPORT=str(report),
    )
    with output.open("xb") as stream:
        try:
            code = subprocess.run(
                argv,
                cwd=gate.REPO_ROOT,
                stdout=stream,
                stderr=subprocess.STDOUT,
                env=env,
                check=False,
            ).returncode
        except OSError as exc:
            stream.write(str(exc).encode())
            code = 127
    _write(
        receipt,
        {
            "SOURCE_SHA": sha,
            "key": key,
            "run_id": run_id,
            "evidence_root": str(root),
            "command": command,
            "exit": code,
            "output": output.name,
            "report": report.name,
            "plan_sha256": hashlib.sha256(raw).hexdigest(),
            "output_sha256": gate._digest(gate._original(root, output.name)),
            "report_sha256": gate._digest(gate._original(root, report.name))
            if report.is_file()
            else "",
        },
    )
    if sha != gate._clean_revision() or plan.read_bytes() != raw:
        raise ValueError("candidate or plan changed")
    if code:
        return code
    if not output.read_bytes().strip() or not report.is_file():
        return 1
    nodes = [row[2] for row in gate._stage_nodes(report)]
    return int(nodes != approved["expected_nodes"] or gate.verdict_from_junit(report)[0] != "PASS")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("key")
    parser.add_argument("command", nargs="+")
    args = parser.parse_args()
    return capture(args.root, args.plan, args.key, args.command)


if __name__ == "__main__":
    raise SystemExit(main())
