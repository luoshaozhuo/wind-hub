"""按原始时标汇总 Redis 写入、队首等待及配额。"""

import collections
import math
import os
import re
import sys
from pathlib import Path

from audit_lines import lines

for m in sys.argv[1:]:
    d = Path(os.environ["W"]) / m
    a, b = [int((d / k).read_text()) for k in ["BEGIN", "END"]]
    counts = collections.Counter()
    delays = collections.defaultdict(list)
    quota = {}
    current = {}
    for line in lines(d / "sink.clock"):
        x = line.split()
        t, p, k = int(x[0]), x[1], x[2]
        if not a <= t < b:
            continue
        if k == "ask":
            quota[p, x[-1]] = t
        if k == "quota" and x[3] == "ems_redis" and (p, x[-1]) in quota:
            delays["quota_ms"].append((t - quota.pop((p, x[-1]))) / 1e6)
        if k == "head_wait":
            delays["head_ms"].append(int(x[4]) / 1e6)
        if k == "loop":
            delays["loop_ms"].append(int(x[3]) / 1e6)
        if k == "gc" and x[3] == "start":
            counts["gc"] += 1
        if k != "write_batch":
            continue
        if x[3] == "start":
            current[p] = t
            delays["source_batches"].append(len(x[-1].split(",")))
            delays["points"].append(int(x[4]))
        else:
            counts["completed"] += 1
            for label, v in zip(
                ("write", "old", "equal", "conflict", "error", "unknown"), x[8:], strict=False
            ):
                counts[label] += int(v)
            if p in current:
                delays["adapter_ms"].append((t - current[p]) / 1e6)
            if int(x[7]):
                delays["write_response_ms"].append((t - int(x[7])) / 1e6)
    if (d / "redis.window").exists():
        evals = [
            list(map(int, r))
            for r in re.findall(
                "cmdstat_eval:calls=(\\d+),usec=(\\d+)", (d / "redis.window").read_text()
            )
        ]
        if len(evals) == 2:
            counts["eval"], counts["eval_us"] = [v - u for u, v in zip(*evals, strict=False)]
    print(m, dict(counts))
    for k, v in delays.items():
        v.sort()
        print(m, k, len(v), *[round(v[math.ceil(q * len(v)) - 1], 4) for q in (0.5, 0.95, 0.99, 1)])
