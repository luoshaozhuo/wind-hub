"""以计划行而非主窗受理计数，额外命令另列。场景 A 无 EM 槽，单列主窗实际受理。"""

import collections
import csv
import gzip
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent


def read(d, n):
    p = d / n
    with gzip.open(p, "rt") if n.endswith(".gz") else open(p) as f:
        yield from csv.reader(f, delimiter="\t")


def table(m):
    d = root / m
    sql = Path(__file__).parent / m / "sql.log"
    errors = {
        r[1]: r[3]
        for line in (sql.read_text().splitlines() if sql.exists() else [])
        if (r := line.split())[0] == "failure"
    }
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
            z["DG_UNKNOWN"] += c[10] == "UNKNOWN"
            z["FAILED_EXPIRED"] += errors.get(cid) == "EXPIRED"
            z["DEVICE_REJECTED"] += errors.get(cid) == "DEVICE_REJECTED"
            z["OVERWRITTEN"] += c[10] == "OVERWRITTEN"
            for v in set(c[8:10]):
                if v not in ("SUCCEEDED", "CONFIRMED_SUCCESS", "APPLIED", "UNPROVEN"):
                    z[v] += 1
    for k, z in out.items():
        print(k, *[z[c] for c in cols], sep="\t")


cols = (
    "total accept wire applied strict missing extra no_sample UNKNOWN INTERRUPTED "
    "OVERWRITTEN SUPERSEDED NOT_SENT FAILED EXPIRED DG_UNKNOWN FAILED_EXPIRED DEVICE_REJECTED"
).split()
print("scene", *cols, sep="\t")
for m in (
    "fault cold1 cold2 cold3 healthy1 healthy2 healthy3 blocked1 blocked2 blocked3 "
    "longb stationa"
).split():
    if (root / m / "plan.tsv.gz").exists():
        table(m)
