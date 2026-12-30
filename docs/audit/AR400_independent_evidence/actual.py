"""补查未发命令或同轴并发造成的严格窗口差异，不改动冻结脚本的统计。"""

import bisect
import collections
import csv
import gzip
import json
import struct
import sys
from datetime import datetime
from pathlib import Path

from audit_lines import lines

d = Path(sys.argv[1])
o = Path(sys.argv[2])


def read(n):
    with gzip.open(o / n, "rt") if n.endswith(".gz") else open(o / n) as s:
        yield from csv.reader(s, delimiter="\t")


def us(x):
    return int(datetime.fromisoformat(x).timestamp() * 1e6)


pairs = {r[0]: int(r[-2]) for r in read("paired.tsv")}
states = {r[2]: r[8] for r in read("commands.tsv")}
fb = collections.defaultdict(list)
for line in lines(d / "grab.gz"):
    if line.startswith("P "):
        _, i, k, t, _, ids, q = line.split()
        continue
    _, j, values = line.split(" ", 2)
    assert i == j
    for a, (pt, v) in enumerate(zip(ids.split(","), json.loads(values), strict=False)):
        if q[a] == "g" and v is not None:
            fb[k, pt].append((us(t), i, struct.pack(">f", v)))
for v in fb.values():
    v.sort()
wire = collections.defaultdict(list)
for r in read("strict.tsv.gz"):
    if r[1] in pairs:
        wire[tuple(r[2:4])].append(pairs[r[1]] // 1000)
for v in wire.values():
    v.sort()
plan = {r[6] for r in read("plan.tsv.gz") if r[5] == "expected"}
counts = collections.Counter()
used = set()
for r in read("strict.tsv.gz"):
    cid = r[1]
    if cid not in plan or cid not in pairs:
        continue
    key = tuple(r[2:4])
    times = wire[key]
    j = bisect.bisect_right(times, pairs[cid] // 1000)
    t = int(r[5])
    u = min(t + 2000000, times[j]) if j < len(times) else t + 2000000
    counts["different_stop"] += u != int(r[6])
    if r[7] not in ("linked", "no_independent_match"):
        continue
    s = fb[key]
    a = bisect.bisect_left(s, (t + 1,))
    b = bisect.bisect_left(s, (u,))
    candidates = [x for x in s[a:b] if x[2] == struct.pack(">f", float(r[4]))]
    counts["actual_match"] += bool(candidates)
    counts["changed"] += bool(candidates) != (r[7] == "linked")
    if candidates:
        sid = key, candidates[0][1]
        counts["reused"] += sid in used
        used.add(sid)
print(d.name, dict(counts))
