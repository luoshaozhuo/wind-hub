"""按独立命令清单复查 B 场 T18～T25、G01～G04。缺失或重复均不计通过。"""

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from tests.support.functional_clock import diagnose
from tests.support.functional_feedback import audit
from tests.support.functional_lineage import _rows

_FIELDS = {
    ("em_timing", "binding"): (),
    ("em_timing", "submit"): ("T18",),
    ("commander_timing", "admission"): ("T19",),
    ("commander_timing", "T20"): ("T20",),
    ("commander_timing", "T21"): ("T21",),
    ("commander_timing", "gateway_rpc"): ("T22", "T23"),
    ("commander_timing", "T24"): ("T24",),
    ("commander_timing", "feedback"): ("T25",),
    ("gateway_timing", "simulation"): ("G01", "G02"),
    ("generator_timing", "model_input"): ("G03", "G04"),
}


def check(trace: Path, commands: list[dict[str, Any]]) -> list[dict[str, Any]]:
    owners = {(c["device"], c["request"], c["cycle"]): c["command"] for c in commands}
    ids = set(owners.values())
    if not ids or len(ids) != len(commands):
        raise ValueError("ambiguous command list")
    index = defaultdict(list)
    for row in _rows(trace, {k[0] for k in _FIELDS}):
        stage, signal = row["stage"], row["signal_id"]
        if (stage, signal) not in _FIELDS:
            continue
        key = (row["device_id"], row.get("request_id"), row.get("cycle_id"))
        cmd = owners.get(key) if signal == "submit" else row.get("command_id")
        if cmd in ids:
            index[cmd, stage, signal].append(row)
    for c in commands:
        issues = []
        details = {}
        stamps = {}
        revisions = set()
        instances = defaultdict(set)
        for (stage, signal), marks in _FIELDS.items():
            rows = index[c["command"], stage, signal]
            if len(rows) != 1:
                issues.append(f"{signal}={len(rows)}")
                continue
            row = rows[0]
            info = details[signal] = row["info"]
            revisions.add(row["config_hash"])
            instances[stage].add(row["instance_id"])
            if (
                row["device_id"] != c["device"]
                or row["quality"] != "GOOD"
                or (
                    stage in {"commander_timing", "em_timing"}
                    and row.get("request_id") != c["request"]
                )
                or (stage == "em_timing" and row.get("cycle_id") != c["cycle"])
            ):
                issues.append(signal + "-identity")
            for mark in marks:
                if not str(info.get(mark, "")).isdigit() or int(info[mark]) <= 0:
                    issues.append(mark)
                else:
                    stamps[mark] = int(info[mark])
        if (
            len(revisions) != 1
            or "" in revisions
            or any(len(v) != 1 or "" in v for v in instances.values())
        ):
            issues.append("instance-or-revision")
        rpc = details.get("gateway_rpc", {})
        gateway = details.get("simulation", {})
        if not rpc.get("execution_id") or rpc["execution_id"] != gateway.get("execution_id"):
            issues.append("execution")
        if not c["applied"] or any(
            [str(d.get("step")), d.get("generation_id")] != c["model"][2:]
            for d in (gateway, details.get("model_input", {}))
        ):
            issues.append("model")
        if (
            c["terminal"] != "CONFIRMED_SUCCESS"
            or details.get("T24", {}).get("state") != "SUCCEEDED"
            or c["feedback"] != "CONFIRMED"
            or details.get("feedback", {}).get("state") != "CONFIRMED"
        ):
            issues.append("terminal-or-feedback")
        if not details.get("binding", {}).get("channel") or details["binding"][
            "channel"
        ] != details.get("submit", {}).get("channel"):
            issues.append("channel")
        c.update(issues=issues, marks=stamps, execution_id=rpc.get("execution_id"))
    return commands


def diagnose_timeouts(results: list[dict[str, Any]], clock: Path, grab: Path) -> None:
    """只附加诊断证据，可靠支路不能代替实时确认。"""
    report = diagnose(clock)
    points = {
        "WTG_SIM01": ("sim_demand_feedback", "sim_q_feedback"),
        "WTG_ADS_SIM": ("ads_demand_feedback", "ads_q_feedback"),
        "WTG_I104_SIM": ("demand_feedback", "i104_q_feedback"),
    }
    windows = defaultdict(list)
    for row in results:
        if row["feedback"] != "TIMEOUT" or not row["sent"]:
            continue
        sent = round(datetime.fromisoformat(row["sent"]).timestamp() * 1e6) * 1000
        end = sent + 10**9
        row["clock_covered"] = report["start_ns"] <= sent and report["end_ns"] >= end
        row["clock_overlap"] = any(
            min(a, b) <= end and max(a, b) >= sent for a, b, *_ in report["jumps"]
        )
        g04 = row["marks"].get("G04")
        row["reliable_after_model"] = None
        if g04 and row["device"] in points:
            point = points[row["device"]][int("reactive_power" in row["point"])]
            row["reliable_after_model"] = False
            windows[row["device"], point].append((max(g04, sent), end, row))
    with grab.open() as stream:
        for line in stream:
            if not line.startswith("V ") or "_feedback" not in line:
                continue
            _, _, device, raw = line.split(maxsplit=3)
            sample = json.loads(raw)
            if sample["quality"] != "good" or type(sample["value"]) not in (float, int):
                continue
            stamp = round(datetime.fromisoformat(sample["sample_time"]).timestamp() * 1e6) * 1000
            for start, stop, item in windows.get((device, sample["point_id"]), []):
                if (
                    start < stamp <= stop
                    and abs(item["target"] - sample["value"]) <= abs(item["target"]) * 2**-24
                ):
                    item["reliable_after_model"] = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--expected", type=int, required=True)
    parser.add_argument("--diagnose", nargs=2, type=Path, metavar=("CLOCK", "GRAB"))
    args = parser.parse_args()
    results = check(args.trace, audit(args.run, args.logs))
    if args.diagnose:
        diagnose_timeouts(results, *args.diagnose)
    for result in results:
        print(json.dumps(result))
    counts = Counter(i for c in results for i in c["issues"])
    print(json.dumps({"commands": len(results), "issues": counts}))
    if counts or len(results) != args.expected:
        raise SystemExit(2)
