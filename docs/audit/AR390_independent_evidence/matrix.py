"""以计划行而非主窗受理计数，额外命令另列。场景 A 无 EM 槽，单列主窗实际受理。"""

import csv, gzip, collections, json, sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent


def read(d, n):
    p = d / n
    with gzip.open(p, "rt") if n.endswith(".gz") else open(p) as f:
        yield from csv.reader(f, delimiter="\t")


def table(m):
    d = root / m
    cmd = {r[2]: r for r in read(d, "commands.tsv")}
    fb = {r[1]: r[7] for r in read(d, "strict.tsv.gz")}
    wire = {r[0] for r in read(d, "paired.tsv")}
    out = collections.defaultdict(collections.Counter)
    for r in read(d, "plan.tsv.gz"):
        ix, _, _, dev, axis, kind, cid, _ = r
        tags = [m]
        if m == "longb" and int(ix) < 3000:
            tags += ["prefix"]
        if m == "stationa":
            tags += ["A-" + axis]
        for label in tags:
            z = out[label]
            if kind == "extra":
                z["extra"] += 1
                continue
            z["total"] += 1
            if cid == "-":
                z["missing"] += 1
                continue
            c = cmd[cid]
            z["accept"] += 1
            z["wire"] += cid in wire
            z["applied"] += c[10] == "APPLIED"
            z["strict"] += fb[cid] == "linked"
            z["no_sample"] += fb[cid] == "no_independent_match"
            for v in set(c[8:11]):
                if v not in ("SUCCEEDED", "CONFIRMED_SUCCESS", "APPLIED", "UNPROVEN"):
                    z[v] += 1
    for k, z in out.items():
        print(k, *[z[c] for c in cols], sep="\t")


cols = "total accept wire applied strict missing extra no_sample UNKNOWN INTERRUPTED OVERWRITTEN SUPERSEDED NOT_SENT FAILED EXPIRED".split()
print("scene", *cols, sep="\t")
for m in "capacity fault cold1 cold2 cold3 healthy1 healthy2 healthy3 blocked1 blocked2 blocked3 reentry1 reentry2 reentry3 stepb longb stationa".split():
    if (root / m / "plan.tsv.gz").exists():
        table(m)
