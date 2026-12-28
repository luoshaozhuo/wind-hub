"""按独立命令清单复查 B 场 T18～T24、G01～G04。缺失或重复均不计通过。"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from tests.support.functional_feedback import audit
from tests.support.functional_lineage import _rows

_FIELDS = {
    ("em_timing", "binding"): (),
    ("em_timing", "submit"): ("T18",),
    ("commander_timing", "admission"): ("T19",),
    ("commander_timing", "T20"): ("T20",),
    ("commander_timing", "T21"): ("T21",),
    ("commander_timing", "protocol_write"): ("T22", "T23"),
    ("commander_timing", "T24"): ("T24",),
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
        if stage in {"gateway_timing", "generator_timing"}:
            index[row["device_id"], stage, signal].append(row)
        elif cmd in ids:
            index[cmd, stage, signal].append(row)
    used = set()
    for c in commands:
        device_event = ""
        issues = []
        details = {}
        stamps = {}
        revisions = set()
        instances = defaultdict(set)
        for (stage, signal), marks in _FIELDS.items():
            rows = index[c["command"], stage, signal]
            if stage == "gateway_timing":
                rows = [
                    r
                    for r in index[c["device"], stage, signal]
                    if r["info"].get("point") == c["point"]
                    and stamps.get("T22", 1) <= int(r["info"].get("G01", 0)) <= stamps.get("T23", 0)
                ]
                if len(rows) == 1:
                    device_event = rows[0].get("command_id", "")
            elif stage == "generator_timing":
                rows = [
                    r
                    for r in index[c["device"], stage, signal]
                    if r.get("command_id") == device_event
                ]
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
        rpc = details.get("protocol_write", {})
        gateway = details.get("simulation", {})
        if not device_event or device_event in used or rpc.get("point") != c["point"]:
            issues.append("execution")
        used.add(device_event)
        if not c["applied"] or any(
            [str(d.get("step")), d.get("generation_id")] != c["model"][2:]
            for d in (gateway, details.get("model_input", {}))
        ):
            issues.append("model")
        if (
            c["terminal"] != "CONFIRMED_SUCCESS"
            or details.get("T24", {}).get("state") != "SUCCEEDED"
        ):
            issues.append("protocol-terminal")
        if not details.get("binding", {}).get("channel") or details["binding"][
            "channel"
        ] != details.get("submit", {}).get("channel"):
            issues.append("channel")
        c.update(issues=issues, marks=stamps, device_event_id=device_event)
    return commands


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--expected", type=int, required=True)
    args = parser.parse_args()
    results = check(args.trace, audit(args.run, args.logs))
    for result in results:
        print(json.dumps(result))
    counts = Counter(i for c in results for i in c["issues"])
    print(json.dumps({"commands": len(results), "issues": counts}))
    if counts or len(results) != args.expected:
        raise SystemExit(2)
