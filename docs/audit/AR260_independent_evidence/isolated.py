"""Kafka 单独二次中断。按发布源序号和两级目标身份计算漏写与重复。"""

import csv, gzip, json, sys, re
from pathlib import Path
from datetime import datetime
from collections import Counter, defaultdict

root, out = map(Path, sys.argv[1:])
out.mkdir(exist_ok=True)
marks = {k: int(t) for k, t in map(str.split, (root / "time").read_text().splitlines())}
acks = defaultdict(set)
for l in (root / "sink.log").open():
    m = re.search(r"AckSync stream=WH_HISTORY seq=(\d+) consumer=(\w+)", l)
    if m:
        acks[m[1]].add(m[2])
batches = {}
expected = {}
targets = defaultdict(list)
with (out / "metrics.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for l in (root / "metrics").open():
        t, v = l.split(" ", 1)
        for k, n in json.loads(v).items():
            if k.startswith("process.reliable.history."):
                w.writerow([t, k, n])
for l in (root / "reread").open():
    t = l.split()
    if t[0] == "J":
        batches[t[1]] = t[2]
    if t[0] == "P":
        stamp = int(datetime.fromisoformat(t[3]).timestamp() * 1e9)
        phase = next((k for k in reversed(marks) if marks[k] <= stamp), "warmup")
        expected[batches[t[1]]] = [t[1], t[2], phase, stamp, len(t[6])]
    if t[0] == "K" and t[1] == "windhub-history":
        targets[t[7], t[6]].append(t[10])
meta = set()
for l in (root / "history.out").open():
    t = l.split()
    if t[0] == "metadata":
        meta.add(t[1])
counts = Counter()
with gzip.open(out / "keys.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for b, (seq, dev, phase, t, n) in expected.items():
        for level in ("business", "protocol"):
            got = targets.pop((b, level), [])
            found = sum(i in meta for i in got)
            counts[phase, len(got), found] += 1
            w.writerow(
                [b, seq, dev, t, n, phase, level, len(acks[seq]), len(got), found]
            )
print(len(expected), len(targets), counts)
