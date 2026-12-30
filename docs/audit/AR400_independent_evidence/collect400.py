"""按真实 Redis 观测、JetStream 批次和 FC04 错误回包复核恢复。"""

import collections
import gzip
import json
import os
from datetime import datetime
from pathlib import Path

from audit_lines import lines

d = Path(os.environ["W"]) / "collect"
o = Path(__file__).parent / "collect"
o.mkdir(exist_ok=True)
err = []
for line in lines(d / "client"):
    x = line.split()
    if len(x) == 6 and x[-1][14:16] == "84":
        err.append([x[0], *x[2:]])
print("errors", err)
times = [int(x[0]) for x in err]


def ns(t):
    return round(datetime.fromisoformat(t).timestamp() * 1e6) * 1000


stats = collections.defaultdict(collections.Counter)
with gzip.open(o / "samples.gz", "wt") as out:
    for line in lines(d / "grab"):
        if not line.startswith("P "):
            continue
        _, i, k, t, u, ids, q, *_ = line.split()
        if not k.startswith("WTG_SIM"):
            continue
        stats[k][tuple(sorted(set(q)))] += 1
        if k == "WTG_SIM01":
            print(i, t, u, q, file=out)
            if any(0 <= ns(u) - x < 500000000 for x in times):
                print(i, t, u, sorted(set(q)))
print(dict(stats))
with gzip.open(o / "redis.gz", "wt") as f:
    c = collections.Counter()
    ages = []
    for line in lines(d / "redis"):
        a, b, raw = line.split(" ", 2)
        row = json.loads(raw)
        print(a, b, json.dumps([None if not x else x[:3] for x in row]), file=f)
        for i, x in enumerate(row):
            c["01" if i < 4 else "other", x[2] if x else "NIL"] += 1
            if x:
                ages.append((int(a) - ns(x[0])) / 1e6)
    print("redis", c, "max_ms_at_send", max(ages))
