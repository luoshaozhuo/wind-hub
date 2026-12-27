"""按真实生效步与原始采集槽复核执行和 EE 历史重算。"""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


def ns(t):
    a = datetime.fromisoformat(t)
    return int(a.timestamp()) * 10**9 + a.microsecond * 1000


d, out = map(Path, sys.argv[1:])
start = int((d / "BEGIN").read_text())
cmd = defaultdict(list)
with gzip.open(out / "commands.tsv.gz", "rt") as f:
    for row in csv.reader(f, delimiter="\t"):
        if row[8] == "APPLIED":
            cmd[row[10], int(row[9])].append(row)
stats = Counter()
slots = Counter()
seen = set()
with gzip.open(out / "steps.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for file in sorted((d / "recordings").glob("*.jsonl")):
        previous = None
        for line in file.open():
            step = json.loads(line)
            gen = step["generation_id"]
            i = step["sequence"]
            key = gen, i
            stats["duplicate"] += key in seen
            seen.add(key)
            if previous is not None:
                stats["nonconsecutive"] += i != previous + 1
            previous = i
            at = ns(step["produced_at"])
            slot = (at - start) // 100000000
            only = step.get("execution_only", False)
            if 0 <= slot < 6000:
                slots[slot] += 1
                stats["in_window"] += 1
                stats["execution_only"] += only
                stats["wrong_width"] += len(step["points"]) != 298
            points = {
                (x["device_id"], x["point_id"]): x["value"] for x in step["points"]
            }
            data = [gen, i, at, slot, int(only), len(step["points"])]
            if key not in cmd:
                w.writerow(data)
            for r in cmd[key]:
                raw = points.get((r[1], r[3]))
                point = (
                    "sim_q_feedback" if "reactive" in r[3] else "sim_demand_feedback"
                )
                read = points.get((r[1], point))
                stats["matched_step"] += 1
                stats["step_value_exact"] += raw == float(r[4])
                stats["step_feedback_exact"] += read == float(r[4])
                w.writerow(data + [r[0], r[1], r[3], r[4], raw, read])
stats["no_recorded_step"] = sum(len(v) for k, v in cmd.items() if k not in seen)
stats["empty_windows"] = 6000 - len(slots)
stats["multiple_steps"] = sum(v > 1 for v in slots.values())
report = {"steps": stats}
for n in ("1", "170", "310", "420"):

    def events(i, n=n):
        path = d / f"{n}-{i}-list.log"
        if not path.exists():
            return None
        return [
            event for line in path.open() for event in json.loads(line).get("items", [])
        ]

    def business(rows):
        return Counter(
            json.dumps(
                {
                    k: v
                    for k, v in row.items()
                    if k not in {"key", "source", "batch_id", "computed_at"}
                },
                sort_keys=True,
            )
            for row in rows
        )

    a = events(1)
    b = events(7)
    report[n] = {
        "online": len(a) if a is not None else None,
        "verdict": Counter(x["effective_verdict"] for x in a or []),
        "replay": len(b) if b is not None else None,
        "difference": sum((business(a) - business(b)).values())
        + sum((business(b) - business(a)).values())
        if a is not None and b is not None
        else None,
    }
(out / "detail.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
