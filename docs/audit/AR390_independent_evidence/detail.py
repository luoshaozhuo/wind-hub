"""为所有异常保留前后命令、入口、许可、批次、实际读写帧和相关输入。"""

from pathlib import Path
import collections, csv, gzip, json, os, sys, bisect
from datetime import datetime

w = Path(os.environ["W"])
root = Path(__file__).parent


def rows(path):
    with gzip.open(path, "rt") if path.suffix == ".gz" else open(path) as f:
        yield from csv.reader(f, delimiter="\t")


def run(m):
    d = w / m
    p = w / ("refined" if m == "longb" else "pub") / m
    o = root / m
    bad = set()
    slots = set()
    times = []
    for l in gzip.open(o / "exceptions.jsonl.gz", "rt"):
        x = json.loads(l)
        for r in [x["command"], *x["neighbors"]]:
            bad.add(r[2])
            times.append(round(datetime.fromisoformat(r[6]).timestamp() * 1e9))
    if m != "stationa":
        for r in rows(p / "plan.tsv.gz"):
            if r[5] != "expected" or r[7] != "linked":
                slots.add(r[0])
                times.append(int(r[1]))
                if r[6] != "-":
                    bad.add(r[6])
    if not times:
        return
    times.sort()

    def close(t):
        i = bisect.bisect_left(times, t - 250000000)
        return i < len(times) and times[i] <= t + 250000000

    with gzip.open(o / "context.gz", "wt", compresslevel=4) as out:
        for n in ["chain.tsv.gz", "versions.tsv.gz", "match.tsv", "inputs.tsv.gz"]:
            if not (p / n).exists():
                continue
            for r in rows(p / n):
                if r[0] in (slots if n.startswith("inputs") else bad):
                    print(n, *r, file=out, sep="\t")
        for n in ("cm390", "dg390", "g2390", "frames", "client", "gateway-g1.cap"):
            if not (d / n).exists():
                continue
            for l in open(d / n):
                x = l.split()
                if not x[0].isdigit() or not close(int(x[0])):
                    continue
                if n == "cm390" and x[4] not in bad:
                    continue
                if n in ("dg390", "g2390") and x[1] != "gc":
                    continue
                if n in ("frames", "client", "gateway-g1.cap"):
                    x[1] = "-"
                    if x[5][14:16] not in ("04", "10", "90", "84", "06"):
                        continue
                print(n, *x, file=out, sep="\t")
    print(m, len(bad), len(slots), flush=True)


for m in sys.argv[1:]:
    run(m)
