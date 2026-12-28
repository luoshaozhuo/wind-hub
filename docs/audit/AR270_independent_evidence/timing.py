"""按原始 UTC 时间和请求号对照控制、反馈和归档，不回填结果。"""

from pathlib import Path
import json, sys, ast, gzip, csv
from collections import Counter, defaultdict
from datetime import datetime

root, out = map(Path, sys.argv[1:3])


def ns(x):
    t = datetime.fromisoformat(x)
    return int(t.timestamp()) * 10**9 + t.microsecond * 1000


for trial in sys.argv[3:]:
    d = root / trial / "B"
    dst = out / trial
    dst.mkdir(exist_ok=True)
    lo, hi = [int((d / k).read_text()) for k in ["BEGIN", "END"]]

    def phase(t):
        return "before" if t < lo else "main" if t < hi else "after"

    events = defaultdict(dict)
    for l in (d / "all.log").open():
        if l[0].isdigit():
            a = json.loads(ast.literal_eval(l.split(" ", 2)[2]))
            events[a["command_id"]][a["event_type"]] = a
    counts = Counter()
    with gzip.open(dst / "cycles.tsv.gz", "wt") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        for l in (d / "rpc.jsonl").open():
            if '"em_timing"' not in l and '"dispatch"' not in l:
                continue
            r = json.loads(l)
            t = int(r["source_ns"])
            s = r["stage"]
            dec = (
                json.loads(r["value"]["value_text"]).get("decision", r.get("signal_id"))
                if s == "em_timing"
                else s
            )
            counts[phase(t), dec] += 1
            w.writerow(
                [
                    t,
                    phase(t),
                    dec,
                    r["device_id"],
                    r.get("request_id"),
                    r.get("command_id"),
                    r.get("signal_id"),
                ]
            )
    print(trial, counts, flush=True)
    groups = defaultdict(list)
    with gzip.open(dst / "timing.tsv.gz", "wt") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(
            [
                "phase",
                "request",
                "command",
                "device",
                "axis",
                "expiry",
                "accepted",
                "executing",
                "completion",
                "residual_ms",
                "state",
                "feedback_time",
                "feedback",
            ]
        )
        for k, e in events.items():
            a = e["ACCEPTED"]
            t = ns(a["occurred_at"])
            g = a["request_id"]
            expiry = ns(json.loads(a["detail_json"])["expires_at"])

            def time(key):
                return ns(e[key]["occurred_at"]) if key in e else None

            c = time("COMPLETED")
            w.writerow(
                [
                    phase(t),
                    g,
                    k,
                    a["device_id"],
                    a["point_id"],
                    expiry,
                    t,
                    time("EXECUTING"),
                    c,
                    (expiry - c) / 1e6 if c else None,
                    e.get("COMPLETED", {}).get("state"),
                    time("FEEDBACK"),
                    e.get("FEEDBACK", {}).get("feedback_state"),
                ]
            )
            if phase(t) == "main":
                groups[g].append(a["device_id"])
    print(
        Counter(map(len, groups.values())),
        [(k, Counter(v)) for k, v in groups.items() if len(v) not in (20, 10)][:3],
        flush=True,
    )
