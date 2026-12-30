"""区分模型推进与可交付快照，统计计划窗中交付步号空洞。"""

import bisect, gzip, sys, os, collections, csv
from pathlib import Path

w = Path(os.environ["W"])
for name in sys.argv[1:]:
    d = w / name
    p = w / ("refined" if name == "longb" else "pub") / name
    o = Path(__file__).parent / name
    a, b = [int((d / x).read_text()) for x in ("BEGIN", "END")]
    begin = {}
    end = {}
    snap = {}
    installed = {}
    counts = collections.Counter()
    for l in open(d / "data-generator.clock"):
        if not any(y in l for y in ["_install_inputs", "_snapshot", "_deliver"]):
            continue
        t, pid, n, ph, s = l.split()
        k = int(s)
        t = int(t)
        if ph == "end" and n == "_install_inputs":
            installed[k] = t
        if ph == "end" and n == "_snapshot":
            snap[k] = t
        if n == "_deliver":
            (begin if ph == "start" else end)[k] = t
    if not begin:
        continue
    steps = list(begin)
    wait = []
    with gzip.open(o / "batches.gz", "wt") as f:
        for j, k in enumerate(steps):
            if not a <= begin[k] < b:
                continue
            prev = steps[j - 1]
            delta = end.get(prev, 0) - snap.get(k, 0)
            wait.append(max(0, delta))
            counts["skipped"] += k - prev - 1
            counts["wait"] += delta > 0
            counts["overlap"] += begin[k] < end.get(prev, 0)
            print(
                k,
                installed.get(k, 0),
                snap.get(k, 0),
                end.get(prev, 0),
                begin[k],
                end.get(k, 0),
                sep="\t",
                file=f,
            )
    wait.sort()
    with gzip.open(p / "plan.tsv.gz", "rt") as f:
        plan = {l.split()[6] for l in f}
    with open(p / "commands.tsv") as f:
        for r in csv.reader(f, delimiter="\t"):
            if r[2] not in plan or r[10] != "APPLIED":
                continue
            step = int(r[11])
            j = bisect.bisect_left(steps, step)
            counts["intermediate"] += step not in begin
            counts["no_following"] += j == len(steps)
    print(
        name,
        len(wait),
        *map(counts.get, ["skipped", "wait", "overlap", "intermediate", "no_following"]),
        wait[int(len(wait) * 0.99)],
        wait[-1],
        flush=True,
    )
