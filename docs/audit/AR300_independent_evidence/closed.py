"""复算封存后 Kafka 与独立 TD 副本的逐键关系，保留提前截面。"""

from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict
import gzip, sys

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name


def rows(n):
    with gzip.open(o / (n + ".tsv.gz"), "rt") as f:
        for line in f:
            yield line.split()


meta = Counter()
td = Counter()
for line in (d / "closed.out").open():
    a = line.split()
    if a[0] == "metadata":
        meta[tuple(a[1:])] += 1
    if a[0] == "td":
        td[tuple(a[1:4])] += 1
target = defaultdict(list)
for line in (d / "segments").open():
    _, topic, p, off, h, dev, lev, b, t, ts, rid = line.split()
    target[b, lev].append((h, meta[rid, h, topic, p, off], p, off))
old = {(b, lev): (status, h) for b, dev, lev, status, h, _ in rows("snapshot")}
acks = {(s, lev): n for s, lev, n, _ in rows("ack")}
c = Counter()
snap = Counter()
with gzip.open(o / "closed.tsv.gz", "wt") as f:
    for b, s, dev, t, phase, n, lev, hits in rows("records"):
        key = (b, lev)
        records = target.pop(key, [])
        status, digest = old.pop(key, ("-", "-"))
        physical = td[dev, lev, str(round(int(t) / 1000))]
        st = acks[s, lev], len(records), sum(x[1] for x in records), physical
        c[st] += 1
        eq = sum(x[0] == digest for x in records)
        if status != "-":
            snap[status, eq] += 1
        print(
            s,
            lev,
            *st,
            status,
            eq,
            ",".join(":".join([x[2], x[3], x[0]]) for x in records),
            sep="\t",
            file=f,
        )
print(
    "ack kafka metadata td",
    c,
    "snapshot",
    snap,
    "unexpected",
    len(target),
    "unmatched snapshot",
    len(old),
    "total metadata",
    meta.total(),
    "td",
    td.total(),
)
