"""将本机只读审计事件与 DG 实际执行旁证分列。"""

import ast, csv, json, sys, gzip
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime
from statistics import median

d, out = map(Path, sys.argv[1:])
events = defaultdict(dict)
acts = {}
for l in (d / "all.log").open():
    if l.startswith("ACTUAL "):
        _, k, dev, state, step, g = l.split()
        acts[k] = (state, step, g)
    elif l[0].isdigit():
        r = json.loads(ast.literal_eval(l.split(" ", 2)[2]))
        events[r["command_id"]][r["event_type"]] = r
groups = Counter()
delays = defaultdict(list)
streak = Counter()
longest = 0


def diff(t, s):
    if t and s:
        return round(
            (datetime.fromisoformat(t) - datetime.fromisoformat(s)).total_seconds()
            * 1000,
            3,
        )


with gzip.open(out, "wt") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(
        "id request dev point accepted executing dispatch deadline completed state feedback sample observation DG step generation successor".split()
    )
    for k, e in events.items():
        a = e["ACCEPTED"]
        c = e.get("COMPLETED", {})
        b = e.get("FEEDBACK", {})
        get = lambda r: json.loads(r.get("detail_json") or "{}")
        s = c.get("state", "MISSING")
        sent = get(c).get("dispatched_at")
        deadline = get(a).get("expires_at")
        state, step, g = acts.get(k, ("UNOBSERVED", "", ""))
        fb = b.get("feedback_state", "NONE")
        pt = a["point_id"]
        groups[s, state, fb] += 1
        t = a["occurred_at"]
        key = a["device_id"], pt
        streak[key] = streak[key] + 1 if fb == "SUPERSEDED" else 0
        longest = max(longest, streak[key])
        if sent and deadline:
            delays[s].append(diff(deadline, sent))
        w.writerow(
            [
                k,
                a["request_id"],
                *key,
                t,
                e.get("EXECUTING", {}).get("occurred_at"),
                sent,
                deadline,
                c.get("occurred_at"),
                s,
                fb,
                b.get("feedback_at"),
                b.get("occurred_at"),
                state,
                step,
                g,
                b.get("feedback_reason") if fb == "SUPERSEDED" else "",
            ]
        )
print(groups, "longest", longest)
for s, v in delays.items():
    print(s, len(v), min(v), median(v), max(v))
reasons = Counter()
for k, e in events.items():
    b = e.get("FEEDBACK", {})
    if b.get("feedback_state") != "SUPERSEDED":
        continue
    successor = b.get("feedback_reason")
    if successor not in events:
        reasons["absent"] += 1
        continue
    other = events[successor]
    a = e["ACCEPTED"]
    nxt = other["ACCEPTED"]
    same = all(
        a.get(key) == nxt.get(key)
        for key in ("config_reference", "device_id", "point_id")
    )
    start = e["COMPLETED"]["occurred_at"]
    elapsed = diff(b["occurred_at"], start)
    after = diff(get(other.get("COMPLETED", {})).get("dispatched_at"), b["occurred_at"])
    reasons[
        same,
        0 <= elapsed < 500,
        after is not None and after >= 0,
        acts.get(k, [0, 1])[1] == acts.get(successor, [0, 2])[1],
    ] += 1
print("same config & point, <500ms, dispatch after event, same step", reasons)
