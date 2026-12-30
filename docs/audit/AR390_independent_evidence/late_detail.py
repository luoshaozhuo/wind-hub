"""按实际进入与返回界定同一步安装区间，不将 OVERWRITTEN 解释成执行。"""

import os, sys, gzip, csv, collections
from pathlib import Path

w = Path(os.environ["W"])
root = Path(__file__).parent
for m in ("blocked3", "longb"):
    d = root / m
    p = w / ("refined" if m == "longb" else "pub") / m
    slots = {}
    cmd = {}
    near = set()
    g = collections.defaultdict(list)
    counts = collections.Counter()
    late = {
        x[0]: list(map(int, x[1:])) for x in (l.split() for l in gzip.open(d / "late.gz", "rt"))
    }
    for l in open(w / m / "data-generator.clock"):
        if " _install_inputs start " in l:
            t, _, _, _, k = l.split()
            slots[int(k)] = int(t)
    for r in csv.reader(open(p / "commands.tsv"), delimiter="\t"):
        k = r[2]
        g[r[3], r[4]].append((r[6], k))
        cmd[k] = r
    for v in g.values():
        v.sort()
        for i, (_, k) in enumerate(v):
            if k in late:
                near.update(x[1] for x in v[max(i - 2, 0) : i + 3])
    with gzip.open(d / "late_detail.gz", "wt") as f:
        for k, (deadline, wire, dg, finish) in late.items():
            x = cmd[k]
            start = slots[int(x[11])]
            counts[x[10], "start_ge_cm" if start >= deadline else "straddle"] += 1
            print("limit", k, deadline, wire, dg, start, finish, x[10], file=f)
        for n in ["versions.tsv.gz", "chain.tsv.gz"]:
            for l in gzip.open(p / n, "rt"):
                if l.split("\t", 1)[0] in near:
                    print(n, l, end="", file=f)
    print(m, counts)
