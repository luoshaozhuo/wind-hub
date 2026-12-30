"""Window summaries for active load, including the diagnostic primary keys."""

import gzip, collections, csv, json, math
from pathlib import Path
from datetime import datetime

root = Path(__file__).parent / "stationa"
a, b = [int((root / k).read_text()) for k in ("BEGIN", "END")]


def stamp(x):
    return round(datetime.fromisoformat(x).timestamp() * 1e6) * 1000


def period(x):
    return (x - a) // 300000000000


def quant(x):
    x = sorted(x)
    return [len(x)] + [round(x[math.ceil(p * len(x)) - 1], 3) for p in (0.5, 0.95, 0.99, 0.999, 1)]


samples = collections.defaultdict(list)
quality = collections.Counter()
for r in csv.reader(gzip.open(root / "samples.gz", "rt"), delimiter="\t"):
    n, dev, t, u, q = r
    t = stamp(t)
    if a <= t < b:
        samples[dev].append((t, (stamp(u) - t) / 1e6))
        quality[dev] += len(q) - q.count("g")
for part in (0, 1, 2):
    intervals = []
    durations = []
    counts = collections.Counter()
    for dev, v in samples.items():
        x = sorted((t, r) for t, r in v if part == 2 or period(t) == part)
        intervals.extend((y[0] - z[0]) / 1e6 for z, y in zip(x, x[1:]))
        durations.extend(r for t, r in x)
        counts[len(x)] += 1
    print("period", part, counts, "interval_ms", quant(intervals), "read_ms", quant(durations))
print("non_good", sum(quality.values()))
prev = None
counts = collections.Counter()
for l in gzip.open(root / "measurements.gz", "rt"):
    t, s = l.split(" ", 1)
    v = json.loads(s)
    if not a <= int(t) < b:
        continue
    cur = v.get("fp_emsGridDispatchAct"), v.get("fp_actInertiaMode")
    if cur != prev:
        print(round((int(t) - a) / 1e9, 3), cur, v.get("fp_emsActLoopRef"), v.get("fp_emsActLimit"))
    counts[cur] += 1
    prev = cur
print("frames", sum(counts.values()))
