"""按完整计划分段复算。各表独立计数，输入时标须先校准到同一时钟域。"""

import csv
import json
import sys
from pathlib import Path
from typing import Any

STAGES = {
    "collector": ("planned_ns", "visible_ns", 100),
    "em": ("slot_ns", "submit_ns", 200),
    "commander": ("accepted_ns", "wire_ns", 100),
}


def assess(stage: str, rows: list[dict[str, str]], budget_ms: int) -> dict[str, Any]:
    """一行一个计划身份，缺少结束证据不允许剔除，零分母不判通过。"""
    start, end, _ = STAGES[stage]
    if not rows or budget_ms <= 0:
        raise ValueError("缺少计划分母或预算非法")
    values: list[int] = []
    seen: set[str] = set()
    late = []
    missing = []
    for row in rows:
        key = row["identity"].strip()
        if not key or key in seen:
            raise ValueError("身份为空或重复")
        seen.add(key)
        if not row.get(start) or not row.get(end):
            missing.append(key)
            continue
        delta = int(row[end]) - int(row[start])
        if delta < 0 or int(row[start]) < 0:
            raise ValueError("时钟或关联错误 " + key)
        values.append(delta)
        deadline = row.get("deadline_ns")
        if delta >= budget_ms * 1_000_000 or (deadline and int(row[end]) >= int(deadline)):
            late.append(key)
    return {
        "stage": stage,
        "budget_ms_exclusive": budget_ms,
        "denominator": len(rows),
        "on_time": len(values) - len(late),
        "late": late,
        "missing": missing,
        "max_ms": max(values) / 1e6 if values else None,
    }


def reconcile(plan: list[str], observations: list[dict[str, str]]) -> list[dict[str, str]]:
    """保留未观测的计划身份，拒绝混入其他场次或重复事件。"""
    expected = {key.strip(): {"identity": key.strip()} for key in plan}
    if "" in expected or len(expected) != len(plan):
        raise ValueError("无效计划身份")
    seen: set[str] = set()
    for row in observations:
        key = row["identity"].strip()
        if key not in expected or key in seen:
            raise ValueError("未知或重复观测 " + key)
        seen.add(key)
        expected[key] = row
    return list(expected.values())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--plan", type=Path, required=True, help="完整计划 CSV，含 identity 列")
    parser.add_argument("--ms", type=int)
    args = parser.parse_args()
    with args.plan.open(encoding="utf-8-sig", newline="") as schedule:
        plan = [row["identity"] for row in csv.DictReader(schedule)]
    with args.csv.open(encoding="utf-8-sig", newline="") as source:
        result = assess(
            args.stage,
            reconcile(plan, list(csv.DictReader(source))),
            STAGES[args.stage][2] if args.ms is None else args.ms,
        )
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
