"""逐命令核对原始 Commander 审计、设定回读与模型执行，避免用终态代替反馈。"""

import argparse
import ast
import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


def feedback_state(events: list[dict[str, Any]], sent: str, target: float) -> str:
    """仅用于三机仿真，核对实际一秒反馈期限和 float32 误差。"""
    final = [x for x in events if x.get("feedback_state") != "PENDING"]
    if not final:
        return "PENDING" if events else "MISSING"
    if len(final) != 1:
        return "CONFLICT"
    event = final[0]
    state = event.get("feedback_state")
    if state in ("TIMEOUT", "UNAVAILABLE"):
        return str(state)
    value = event.get("feedback_value")
    if (
        state != "CONFIRMED"
        or value is None
        or type(value) not in (int, float)
        or not math.isfinite(value)
        or not math.isfinite(target)
    ):
        return "INVALID"
    try:
        a, b = datetime.fromisoformat(sent), datetime.fromisoformat(event["feedback_at"])
        if (
            a.tzinfo
            and b.tzinfo
            and 0 < (b - a).total_seconds() <= 1
            and abs(value - target) <= abs(target) * 2**-24
        ):
            return "CONFIRMED"
    except (KeyError, TypeError, ValueError):
        return "INVALID"
    return "INVALID"


def audit(run: Path, logs: list[Path]) -> list[dict[str, Any]]:
    """从两轮执行流取分母，以事件 ID 去重，拒绝冲突回执。"""
    commands: dict[str, tuple[str, str, str]] = {}
    for log in logs:
        with log.open() as stream:
            for line in stream:
                if not line.startswith("{"):
                    continue
                frame = json.loads(line)
                if frame["kind"] == "control_execution":
                    data = frame["data"]["data"]
                    for item in data["items"]:
                        cmd = item["command_id"]
                        identity = (item["device_id"], data["request_id"], data["cycle_id"])
                        if not cmd or commands.setdefault(cmd, identity) != identity:
                            raise ValueError("conflicting command")
    if not commands:
        raise ValueError("no observed commands")
    seen: dict[str, dict[str, Any]] = {}
    events: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    actual: dict[str, list[str]] = {}
    with run.open() as stream:
        for line in stream:
            if "windhub.commander.audit b" in line:
                event = json.loads(ast.literal_eval(line.split("windhub.commander.audit ", 1)[1]))
                event_id = event["event_id"]
                if event_id in seen:
                    if event != seen[event_id]:
                        raise ValueError("conflicting event")
                    continue
                seen[event_id] = event
                events[event["command_id"]][event["event_type"]].append(event)
            elif "ACTUAL " in line:
                cmd, *fields = line.split("ACTUAL ", 1)[1].split()
                if actual.setdefault(cmd, fields) != fields:
                    raise ValueError("conflicting execution")
    results = []
    for cmd, (device, request, cycle) in commands.items():
        records = events[cmd]
        (accepted,) = records["ACCEPTED"]
        (completed,) = records["COMPLETED"]
        if (
            accepted["device_id"] != device
            or accepted["request_id"] != request
            or any(x["device_id"] != device for x in records["FEEDBACK"])
        ):
            raise ValueError("identity mismatch")
        sent = json.loads(completed.get("detail_json") or "{}").get("dispatched_at")
        feedback = feedback_state(records["FEEDBACK"], sent, float(accepted["requested_value"]))
        model = actual.get(cmd, [])
        applied = (
            len(model) == 4
            and model[:2] == [device, "APPLIED"]
            and model[2].isdigit()
            and bool(model[3])
        )
        results.append(
            {
                "command": cmd,
                "device": device,
                "request": request,
                "cycle": cycle,
                "terminal": completed["outcome"],
                "feedback": feedback,
                "point": accepted["point_id"],
                "target": float(accepted["requested_value"]),
                "sent": sent,
                "feedback_events": [e.get("occurred_at") for e in records["FEEDBACK"]],
                "applied": applied,
                "model": model,
            }
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("logs", type=Path, nargs="+")
    parser.add_argument("--expected", type=int, required=True)
    args = parser.parse_args()
    rows = audit(args.run, args.logs)
    for row in rows:
        print(json.dumps(row))
    print(json.dumps({"count": len(rows), "feedback": Counter(r["feedback"] for r in rows)}))
    if len(rows) != args.expected or any(
        r["feedback"] != "CONFIRMED" or not r["applied"] or r["terminal"] != "CONFIRMED_SUCCESS"
        for r in rows
    ):
        raise SystemExit(2)
