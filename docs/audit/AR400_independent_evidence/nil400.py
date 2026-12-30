"""投影 A 场每个 NIL 前后三次独立观测和源批、分发与写入时间界。"""

import bisect
import collections
import gzip
import json
import os
from datetime import datetime
from pathlib import Path

from audit_lines import lines

d = Path(os.environ["W"]) / "stationa"
dst = Path(__file__).parent / "stationa"
a, b = [int((d / k).read_text()) for k in ("BEGIN", "END")]


def ns(s):
    return round(datetime.fromisoformat(s).timestamp() * 1e6) * 1000


samples = collections.defaultdict(list)
batch = {}
for line in lines(d / "grab"):
    if line.startswith("J "):
        _, i, k, *_ = line.split()
        batch[i] = k
    if line.startswith("P "):
        _, i, dev, s, t, ids, q, *_ = line.split()
        if dev.startswith("WTG_SIM"):
            samples[dev].append((ns(s), ns(t), batch[i]))
for v in samples.values():
    v.sort()
trace = collections.defaultdict(list)
waiting = {}
for line in lines(d / "sink.clock"):
    r = line.split()
    t, p, f, h = r[:4]
    if f == "_on_message" and h == "end":
        trace[r[5]].append(["nats", int(r[4]), int(t)])
    if f == "write_batch":
        if h == "start":
            waiting[p] = (int(t), r[9].split(","))
        elif p in waiting:
            begin, keys = waiting.pop(p)
            for key in keys:
                trace[key].append(["adapter", begin, int(r[7]), int(t), *map(int, r[8:])])
rows = []
for line in lines(d / "redis.obs"):
    t, u, data = line.split(" ", 2)
    rows.append((int(t), int(u), json.loads(data)))
cnt = collections.Counter()
with gzip.open(dst / "nil.jsonl.gz", "wt") as out:
    for j, (t, u, values) in enumerate(rows):
        if not a <= t < b:
            continue
        for i, v in enumerate(values):
            if v:
                continue
            dev = f"WTG_SIM{i//4+1:02}"
            series = samples[dev]
            pos = bisect.bisect_left(series, (t,))
            prev = next((r[i] for _, _, r in rows[:j][::-1] if r[i]), None)
            expiry = (ns(prev[0]) // 1000000 + 500) * 1000000 if prev else None
            status = (
                "prior_expired"
                if expiry and expiry <= t
                else "crossed"
                if expiry and expiry <= u
                else "unknown"
            )
            cnt[dev, i % 4, status] += 1
            print(
                json.dumps(
                    {
                        "t": t,
                        "u": u,
                        "key": i,
                        "previous_expiry": expiry,
                        "status": status,
                        "observations": [(s, e, r[i]) for s, e, r in rows[j - 3 : j + 4]],
                        "source": [(*r, trace[r[2]]) for r in series[max(0, pos - 8) : pos + 4]],
                    }
                ),
                file=out,
            )
print(cnt)
