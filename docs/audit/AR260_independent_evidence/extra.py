"""附加场次全程命令与故障场逐键清单。预热和主窗分开。"""

import ast, csv, json, gzip, sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

root, out = map(Path, sys.argv[1:])
for name in [
    "inside",
    "pfr",
    "inr",
    "pvr",
    "trialone",
    "trialten",
    "trialtenp",
    "trialtenq",
    "trialtenp2",
    "trialtenc",
]:
    d = root / name / "B"
    lo, hi = [int((d / f).read_text()) for f in ("BEGIN", "END")]
    events = defaultdict(dict)
    acts = {}
    for line in (d / "all.log").open():
        if line.startswith("ACTUAL "):
            _, k, device, state, step, g = line.split()
            acts[k] = [state, step, g]
        elif line[0].isdigit():
            a = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
            events[a["command_id"]][a["event_type"]] = a
    counts = Counter()
    with gzip.open(out / name / "all.tsv.gz", "wt") as f:
        wr = csv.writer(f, delimiter="\t", lineterminator="\n")
        for key, e in events.items():
            a = e["ACCEPTED"]
            t = int(datetime.fromisoformat(a["occurred_at"]).timestamp() * 1e9)
            phase = "warmup" if t < lo else "main" if t < hi else "after"
            c = e.get("COMPLETED", {})
            fb = e.get("FEEDBACK", {})
            act = acts.get(key, ["UNKNOWN", "", ""])
            wr.writerow(
                [
                    phase,
                    t,
                    key,
                    a.get("request_id"),
                    a["device_id"],
                    a["point_id"],
                    a["requested_value"],
                    c.get("state"),
                    c.get("error_code"),
                    fb.get("feedback_state"),
                    *act,
                ]
            )
            counts[phase, c.get("state"), fb.get("feedback_state"), act[0]] += 1
    print(name, counts)
d = root / "offline-world"
o = out / "offline"
o.mkdir(exist_ok=True)
marks = {
    k: int(t)
    for k, t in (line.split() for line in (d / "time").read_text().splitlines())
}
with (o / "metrics.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for p in ("metrics", "metrics2", "metrics3"):
        for l in (d / p).open():
            t, v = l.split(" ", 1)
            for k, n in json.loads(v).items():
                if k.startswith("process.reliable.history."):
                    w.writerow([p, t, k, n])
for k, t in marks.items():
    rows = [l.split() for l in (d / ("js." + k)).read_text().splitlines()]
    print(
        k,
        t,
        next(r[1] for r in rows if r[0] == "WH_HISTORY"),
        sum(
            int(r[2]) + int(r[3])
            for r in rows
            if r[1] == "explicit" and r[0] != "timing_kafka"
        ),
    )
batches = {}
source = {}
targets = Counter()
counts = Counter()
for l in (d / "reread").open():
    t = l.split()
    if t[0] == "J":
        batches[t[1]] = t[2]
    if t[0] == "P":
        ts = int(datetime.fromisoformat(t[3]).timestamp() * 1e9)
        k = next((k for k in reversed(marks) if marks[k] <= ts), "warmup")
        source[batches[t[1]]] = (t[1], t[2], ts, k, len(t[6]))
    if t[0] == "K":
        targets[t[7], t[1], t[6]] += 1
with gzip.open(o / "records.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for b, (seq, dev, t, k, n) in source.items():
        for level in ("business", "protocol"):
            got = targets[b, "windhub-history", level]
            counts[k, got] += 1
            w.writerow([b, seq, dev, t, k, n, level, got])
print(counts)
