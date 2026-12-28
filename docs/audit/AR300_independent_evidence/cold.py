import csv
import gzip
import hashlib
import json
import re
import sqlite3
import struct
import sys
import tarfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from core.domain.ordered_record import OrderedRecord

root = Path(sys.argv[1])
out = Path(__file__).parent
d = root / sys.argv[2]
o = out / sys.argv[2]
o.mkdir(exist_ok=True)
marks = {k: int(t) for k, t in (line.split() for line in (d / "time").read_text().splitlines())}
with (o / "metrics.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for p in ("metrics", "metrics2", "metrics3"):
        for line in (d / p).open():
            t, v = line.split(" ", 1)
            for k, n in json.loads(v).items():
                if k.startswith("process.reliable.history."):
                    w.writerow([p, t, k, n])
for k, t in marks.items():
    rows = [line.split() for line in (d / ("js." + k)).read_text().splitlines()]
    print(
        k,
        t,
        next(r[1] for r in rows if r[0] == "WH_HISTORY"),
        sum(int(r[2]) + int(r[3]) for r in rows if r[1] == "explicit" and r[0] != "timing_kafka"),
    )
batches = {}
source = {}
targets = Counter()
counts = Counter()
for line in (d / "reread").open():
    t = line.split()
    if t[0] == "J":
        batches[t[1]] = t[2]
    if t[0] == "P":
        ts = int(datetime.fromisoformat(t[3]).timestamp() * 1e9)
        k = next((k for k in reversed(marks) if marks[k] <= ts), "warmup")
        source[batches[t[1]]] = (t[1], t[2], ts, k, len(t[6]))
    if t[0] == "K":
        targets[t[7], t[1], t[6]] += 1
with gzip.open(o / "records.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for b, (seq, dev, t, k, n) in source.items():
        for level in ("business", "protocol"):
            got = targets[b, "windhub-history", level]
            counts[k, got] += 1
            w.writerow([b, seq, dev, t, k, n, level, got])
print(counts)


def sha(v):
    return hashlib.sha256(v).digest()


meta = Counter()
td = Counter()
snap = Counter()
routes = {}
for line in (d / "history.out").open():
    t = line.split()
    if t[0] == "metadata":
        meta[tuple(t[1:])] += 1
    if t[0] == "td":
        td[tuple(t[1:4])] += 1
with gzip.open(o / "kafka.tsv.gz", "wt") as f:
    for line in (d / "reread").open():
        t = line.split()
        if t[0] != "K":
            continue
        _, topic, p, off, h, dev, lev, b, ts, stamp, rid = t
        meta[rid, h, topic, p, off] -= 1
        td[dev, lev, str(round(datetime.fromisoformat(ts).timestamp() * 1e6))] -= 1
        print(b, dev, lev, p, off, h, rid, ts, sep="\t", file=f)
print("meta/td differences", sum(map(abs, meta.values())), sum(map(abs, td.values())))
with tarfile.open(d / "saved.tar") as ar, gzip.open(o / "snapshot.tsv.gz", "wt") as f:
    for m in ar:
        if not m.name.endswith(".bin"):
            continue
        s = ar.extractfile(m)
        raw = s.read(48)
        size, count, digest = struct.unpack("!QQ32s", raw)
        assert m.size == size
        for _ in range(count):
            h, length, v = struct.unpack("!II32s", s.read(40))
            j = s.read(h)
            payload = s.read(length)
            assert sha(j + payload) == v
            scope, key, stripe, event, dev, sample, n, status = json.loads(j)
            assert digest == sha(raw[:16] + scope.encode())
            b = sample.split(".")[0]
            lev = OrderedRecord.decode(payload).identity.data_level.value
            hits = targets[b, "windhub-history", lev]
            snap[status, hits] += 1
            print(b, dev, lev, status, sha(payload).hex(), hits, sep="\t", file=f)
        assert not s.read(1)
print(snap)

db = sqlite3.connect(
    (d / ("ar300" + sys.argv[2] + ".db")).resolve().as_uri() + "?mode=ro&immutable=1",
    uri=True,
)
routes = {
    "wh_" + sha(i.encode()).hex()[:36]: level
    for i, level in db.execute("select id,data_level from task_delivery")
}
acks = Counter()
for line in (d / "sink.final").open():
    m = re.search(r"AckSync stream=WH_HISTORY seq=(\d+) consumer=(\w+) attempt=(\d+)", line)
    if m:
        acks[m[1], routes[m[2]]] += 1
c = Counter()
with gzip.open(o / "ack.tsv.gz", "wt") as f:
    for b, (seq, _dev, _t, _k, _n) in source.items():
        for lev in ("protocol", "business"):
            got = targets[b, "windhub-history", lev]
            count = acks.pop((seq, lev), 0)
            c[count, got] += 1
            print(seq, lev, count, got, sep="\t", file=f)
print("source_ack/kafka", c, "unmatched", len(acks))
