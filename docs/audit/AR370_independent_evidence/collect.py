"""将设备、采集、发布、控制各轴计算时刻与固定控制窗口对齐。"""

import ast
import collections
import csv
import gzip
import json
import sys
from datetime import datetime

from analyze import lines, quant, root


def one(m):
    d = root / m
    o = root / "pub" / m
    b, e = [int((d / k).read_text()) for k in ("BEGIN", "END")]
    x, y, z = map(int, (d / "clock").read_text().split())
    offset = (x + z) // 2 - y
    devices = collections.defaultdict(list)
    pub = {}
    s = collections.defaultdict(list)
    err = collections.Counter()
    for entry in lines(d / "collector.clock"):
        t, p, n, *a = entry.split()
        t = int(t)
        if n == "sample":
            dev = a.pop(0)
            due, start, end, skip, done, stamp = map(int, a)
            if b <= due + offset < e:
                devices[dev].append((due + offset, start, end, skip, done + offset, stamp * 1000))
        if n == "pub":
            pub[a[0]] = int(a[1]), t
            if b <= t < e:
                for k, v in zip(("dropped", "failed", "qmax"), a[3:], strict=False):
                    err[k] = max(err[k], int(v))
    callbacks = {}
    for entry in lines(d / "sink.clock"):
        t, p, n, *a = entry.split()
        if n == "_on_message":
            callbacks[a[2]] = int(a[1])
    by = {}
    for entry in lines(d / "grab"):
        if entry.startswith("J "):
            bid = entry.split()[2]
        if entry.startswith("P "):
            _, i, dev, at, mark, *_ = entry.split()
            ts, pt = [round(datetime.fromisoformat(t).timestamp() * 1e6) * 1000 for t in (at, mark)]
            by[dev, ts] = bid, pt
            if b <= ts < e:
                if bid not in pub or bid not in callbacks:
                    err["unlinked"] += 1
                    continue
                a, r = pub[bid]
                s["stamp_send"].append(a - ts)
                s["puback"].append(r - a)
                s["send_callback"].append(callbacks[bid] - a)
    devs = {}
    with gzip.open(o / "collector.tsv.gz", "wt") as f:
        for k, rows in sorted(devices.items()):
            stamps = [r[-1] for r in rows]
            devs[k] = {
                "samples": len(rows),
                "skip": sum(r[3] for r in rows),
                "interval": quant([v - u for u, v in zip(stamps, stamps[1:], strict=False)]),
                "late": sum(r[4] - r[0] >= 100000000 for r in rows),
            }
            for row in rows:
                bid, pt = by.get((k, row[-1]), ("-", 0))
                print(
                    k, *row, bid, pt, *pub.get(bid, (0, 0)), callbacks.get(bid, 0), sep="\t", file=f
                )
                s["poll"].append(row[2] - row[1])
                s["scheduled_actual"].append(row[1] - row[0])
    out = {"devices": devs, "counts": err, "ms": {k: quant(v) for k, v in s.items()}}
    (o / "collector.json").write_text(json.dumps(out, indent=2))
    with gzip.open(o / "internal.tsv.gz", "rt") as src:
        slots = {int(r[1]) for r in csv.reader(src, delimiter="\t")}
    with open(o / "use.tsv", "w") as f:
        for entry in lines(d / "diagnostic"):
            if entry.startswith("('use'"):
                _, i, ch, marks, t = ast.literal_eval(entry)
                if i in slots:
                    print(i, ch, *(marks[:5] if marks else [0] * 5), t, sep="\t", file=f)
    print(m, err, len(devs), sum(r["samples"] for r in devs.values()))


for m in sys.argv[1:]:
    one(m)
