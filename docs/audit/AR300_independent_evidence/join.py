"""对同一时刻附近的独立读面做集合差，不把截断处当作丢失。"""

import gzip
import hashlib
import json
import struct
import sys
import tarfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name


def rows(name):
    with gzip.open(o / (name + ".tsv.gz"), "rt") as f:
        for s in f:
            yield s.strip().split("\t")


snaps = defaultdict(dict)
for phase in ["saved", "recovered", "killed", "final"]:
    path = d / (phase + ".tar")
    if not path.exists():
        continue
    with tarfile.open(path) as a:
        for m in a:
            if not m.name.endswith(".bin"):
                continue
            f = a.extractfile(m)
            size, n, h = struct.unpack("!QQ32s", f.read(48))
            for _ in range(n):
                i, j, v = struct.unpack("!II32s", f.read(40))
                header, payload = f.read(i), f.read(j)
                assert hashlib.sha256(header + payload).digest() == v
                snaps[hashlib.sha256(payload).hexdigest()][phase] = json.loads(header)[-1]
meta = set()
td = set()
for line in (d / "history.out").open():
    s = line.split()
    if s[0] == "metadata":
        meta.add(tuple(s[1:]))
    if s[0] == "td":
        td.add(tuple(s[1:4]))
kafka = defaultdict(list)
for b, dev, level, p, off, h, rid, t in rows("kafka"):
    ts = str(round(datetime.fromisoformat(t).timestamp() * 1e6))
    kafka[b, level].append((h, (rid, h, "windhub-history", p, off) in meta, (dev, level, ts) in td))
ack = {(s, level): a for s, level, a, _ in rows("ack")}
stats = Counter()
old = {(b, level): h for b, _, level, _, h, _ in rows("snapshot")}
with gzip.open(o / "join.tsv.gz", "wt") as f:
    for b, s, _dev, _t, _phase, _n, level, hits in rows("records"):
        k = kafka[b, level]
        assert len(k) == int(hits)
        h = old.get((b, level))
        status = snaps[h] if h else {}
        same = sum(x[0] == h for x in k)
        state = (
            ack[s, level],
            len(k),
            status.get("saved", "-"),
            same,
            status.get("final", "-"),
            sum(x[1] for x in k),
            sum(x[2] for x in k),
        )
        stats[state] += 1
        print(
            s,
            level,
            *state,
            status.get("recovered", "-"),
            status.get("killed", "-"),
            sep="\t",
            file=f,
        )
print("ack,k,saved,same,final,metadata,td", stats)
print("files", Counter(p for v in snaps.values() for p in v))
print(
    "duplicate keys",
    sum(len(k) > 1 for k in kafka.values()),
    "conflict",
    sum(len({x[0] for x in k}) > 1 for k in kafka.values()),
)
