"""按原采集批次核对输入，以代次、执行步、命令三键复核，逐通道保留方向。"""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


def ns(t):
    x = datetime.fromisoformat(t)
    return int(x.timestamp()) * 10**9 + x.microsecond * 1000


def rows(name):
    with gzip.open(out / (name + ".tsv.gz"), "rt") as f:
        yield from csv.reader(f, delimiter="\t")


d, out = map(Path, sys.argv[1:])
start = int((d / "BEGIN").read_text())
batches = {r[0]: (r[1], int(r[2])) for r in rows("slots")}
changes = defaultdict(list)
counts = Counter()
with gzip.open(out / "inputs.tsv.gz", "wt") as f:
    wr = csv.writer(f, delimiter="\t", lineterminator="\n")
    for line in (d / "grab").open():
        if not line.startswith("I "):
            continue
        _, seq, dev, v = line.split(" ", 3)
        a = json.loads(v)
        k = a["sample_id"].split(".")[0]
        if k not in batches:
            continue
        stamp = ns(a["sample_time"])
        assert batches[k] == (dev, (stamp - start) // 100000000)
        pt = a["point_id"]
        val = a["value"]
        q = a["quality"]
        counts[pt] += 1
        wr.writerow([seq, k, dev, pt, stamp, val, q])
        if not changes[pt] or changes[pt][-1][1:] != [val, q]:
            changes[pt].append([(stamp - start) / 1e9, val, q])
bykey = {r[0]: r for r in rows("commands")}
times = {}
for line in (d / "restart.t").open():
    if '"generator_timing"' not in line:
        continue
    a = json.loads(line)
    k = a.get("command_id")
    if k in bykey:
        v = json.loads(a["value"]["value_text"])
        if "G04" not in v:
            continue
        assert k not in times
        times[k] = v
steps = defaultdict(list)
for k, v in times.items():
    steps[v["generation_id"], v["step"]].append(k)
totals = Counter()
with gzip.open(out / "execution.tsv.gz", "wt") as f:
    wr = csv.writer(f, delimiter="\t", lineterminator="\n")
    for file in sorted((d / "recordings").glob("*.jsonl")):
        last = {}
        for line in file.open():
            a = json.loads(line)
            g, i = a["generation_id"], a["sequence"]
            values = {(x["device_id"], x["point_id"]): x["value"] for x in a["points"]}
            for k in steps.get((g, i), []):
                row = bykey[k]
                dev, point, target = row[1], row[3], float(row[4])
                at = times[k]
                expiry = ns(row[5]) if row[5] else None
                old = last.get((dev, point))
                now = values[dev, point]
                read = values[
                    dev,
                    "sim_q_feedback" if "reactive" in point else "sim_demand_feedback",
                ]
                direction = (
                    "baseline"
                    if old is None
                    else "flat"
                    if target == old
                    else "same"
                    if (target - old) * (now - old) > 0
                    else "unchanged"
                    if now == old
                    else "opposite"
                )
                totals[direction] += 1
                totals["step_exact"] += now == target
                totals["feedback_exact"] += read == target
                totals["past_limit"] += bool(expiry and int(at["G04"]) >= expiry)
                totals[row[6]] += 1
                totals["extra_generation"] += row[8] != "APPLIED"
                totals["execution_only"] += a.get("execution_only", False)
                wr.writerow(
                    [
                        k,
                        g,
                        i,
                        at["G03"],
                        at["G04"],
                        expiry,
                        dev,
                        point,
                        old,
                        target,
                        now,
                        read,
                        direction,
                        int(a.get("execution_only", False)),
                    ]
                )
            last = values
periods = defaultdict(list)
for t, m, c, v, _o in sorted(rows("modes")):
    a = periods[c]
    if not a or a[-1][1] != m:
        a.append([(int(t) - start) / 1e9, m, float(v)])
report = {
    "input_counts": counts,
    "changes": changes,
    "modes": periods,
    "timestamps": len(times),
    "executions": totals,
}
(out / "witness.json").write_text(json.dumps(report, indent=2))
print(len(times), totals)
