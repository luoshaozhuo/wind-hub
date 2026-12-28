"""逐项关联十机请求、实际安装、工业源批次和反馈时刻。"""

import ast, csv, json, sys, gzip
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

root, out = map(Path, sys.argv[1:])
d = root / "trialtenp2" / "B"
events = defaultdict(dict)
acts = {}
samples = {}


def stamp(t):
    return datetime.fromisoformat(t)


for line in (d / "grab").open():
    if line.startswith("I ") and "readback_" in line:
        _, seq, dev, raw = line.split(" ", 3)
        a = json.loads(raw)
        samples[dev, a["point_id"], stamp(a["sample_time"])] = a
for line in (d / "all.log").open():
    if line.startswith("ACTUAL "):
        _, key, dev, state, step, g = line.split()
        acts[key] = (state, step, g)
    elif line[0].isdigit():
        a = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
        events[a["command_id"]][a["event_type"]] = a
groups = defaultdict(list)
with gzip.open(out / "trialtenp2" / "match.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for key, ev in events.items():
        a = ev["ACCEPTED"]
        dev = a["device_id"]
        rid = a["request_id"]
        b = ev.get("FEEDBACK", {})
        c = ev.get("COMPLETED", {})
        sent = json.loads(c.get("detail_json") or "{}").get("dispatched_at")
        t = b.get("feedback_at")
        pt = "readback_reactive" if "reactive" in a["point_id"] else "readback_active"
        p = samples.get((dev, pt, stamp(t)), {}) if t else {}
        state, step, g = acts.get(key, ("UNKNOWN", "", ""))
        deadline = json.loads(a["detail_json"])["expires_at"]
        ok = bool(
            state == "APPLIED"
            and b.get("feedback_state") == "CONFIRMED"
            and p.get("quality") == "good"
            and sent
            and stamp(sent) < stamp(deadline)
            and 0 < (stamp(t) - stamp(sent)).total_seconds() <= 1
            and stamp(c["occurred_at"]) <= stamp(t)
            and float(p["value"]) == b["feedback_value"]
            and abs(float(a["requested_value"]) - float(p["value"])) <= b["tolerance"]
        )
        groups[rid].append((dev, pt, ok))
        w.writerow(
            [
                rid,
                key,
                dev,
                pt,
                a["requested_value"],
                sent,
                deadline,
                state,
                step,
                g,
                t,
                p.get("sample_id"),
                p.get("value"),
                p.get("quality"),
                ok,
            ]
        )
print(
    Counter(
        (len(v), len(set((d, p) for d, p, _ in v)), sum(x for _, _, x in v))
        for v in groups.values()
    )
)
