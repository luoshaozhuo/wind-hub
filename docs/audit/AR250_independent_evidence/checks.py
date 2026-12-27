"""复算采用例外、控制切换、逐次接纳及历史预算。使用目录中的脱敏原件。"""

import csv, gzip, json
from collections import Counter, defaultdict
from pathlib import Path

root = Path(__file__).parent


def rows(name):
    with gzip.open(root / name, "rt") as f:
        yield from csv.reader(f, delimiter="\t")


a = list(rows("A/adoption.tsv.gz"))[1:]
print("farm", len(a), Counter(r[3] for r in a), Counter(r[14] for r in a))
for i, r in enumerate(a):
    if r[1] != r[5]:
        print("transition", r[0], r[1], r[5], a[i + 1][5])
print("reactive mismatch", sum(r[2] != r[6] for r in a))
for s in ["B", "inside"]:
    last = {}
    edges = Counter()
    for row in rows(s + "/modes.tsv.gz"):
        t, mode, channel = row[:3]
        if last.get(channel) != mode:
            edges[last.get(channel), mode] += 1
            last[channel] = mode
    print(s, edges)
for d in sorted(root.glob("trialten*")):
    r = defaultdict(list)
    for a in rows(d.name + "/all.tsv.gz"):
        r[a[0], a[3]].append(a)
    print(
        d.name,
        Counter(
            (
                phase,
                len(a),
                sum(x[10] == "APPLIED" for x in a),
                sum(x[9] == "CONFIRMED" for x in a),
            )
            for (phase, k), a in r.items()
        ),
    )
samples = defaultdict(list)
with gzip.open(root / "inside/metrics.gz", "rt") as f:
    for line in f:
        t, data = line.split(" ", 1)
        for key, v in json.loads(data).items():
            if key.startswith("process.reliable.history."):
                samples[key.split(".")[-1]].append((int(t), v))
for k, x in samples.items():
    print(k, len(x), max(v for _, v in x), x[-1][1])
for k in ("pending", "used_bytes"):
    x = samples[k]
    i = max(range(len(x)), key=lambda j: x[j][1])
    print(
        k,
        "peak to next zero seconds",
        next(((t - x[i][0]) / 1e9 for t, v in x[i:] if not v), None),
    )
