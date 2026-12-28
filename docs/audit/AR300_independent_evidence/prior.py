"""只读 AR280 原记录，按源序号、等级、阶段和快照重算。"""

import csv
import gzip
import sys
from collections import Counter
from pathlib import Path

d = Path(sys.argv[1])


def read(name):
    with gzip.open(d / "offline" / (name + ".tsv.gz"), "rt") as stream:
        yield from csv.reader(stream, delimiter="\t")


a = {(s, level): (int(m), int(n)) for s, level, m, n in read("ack")}
s = {(b, level): k for b, dev, level, k, h, x in read("snapshot")}
phases = Counter()
totals = Counter()
for b, i, dev, _t, p, _n, lev, got in read("records"):
    ack, target = a.pop((i, lev))
    assert target == int(got)
    k = "hit" if target else "source" if not ack else s.get((b, lev), "other")
    totals[k] += 1
    if k == "other":
        phases[p] += 1
    if i == "4238":
        print(i, dev, b, lev, k, ack, target)
assert not a
print(totals, phases)
for case in ["healthy", "blocked"]:
    bad = Counter()
    with (d / case / "quality.tsv").open() as f:
        for row in csv.reader(f, delimiter="\t"):
            if set(row[4]) != {"g"}:
                bad[row[1]] += 1
                print(case, row[1], row[2], Counter(row[4]))
    print(case, bad)
