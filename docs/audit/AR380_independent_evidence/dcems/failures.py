"""Report nearest independent readings on each side of a failed reactive window."""

import csv, json, gzip, bisect, collections
from datetime import datetime
from pathlib import Path

d = Path(__file__).parent / "stationa"
samples = {x[0]: x for x in csv.reader(gzip.open(d / "samples.gz", "rt"), delimiter="\t")}
fb = collections.defaultdict(list)
for line in gzip.open(d / "readbacks.gz", "rt"):
    n, data = line.split(None, 1)
    _, dev, t, u, q = samples[n]
    i, v = json.loads(data)["readback_reactive"]
    fb[dev].append((int(datetime.fromisoformat(t).timestamp() * 1e6), n, v, q[i]))
for x in fb.values():
    x.sort()
c = collections.Counter()
for x in csv.reader(gzip.open(d / "strict.tsv.gz", "rt"), delimiter="\t"):
    phase, cid, dev, axis, val, a, b, state = x[:8]
    if phase != "main" or state == "linked":
        continue
    a, b = int(a), int(b)
    v = fb[dev]
    i = bisect.bisect_left(v, (a + 1,))
    j = bisect.bisect_left(v, (b,))
    reason = state
    if state == "no_independent_match":
        reason = "closed_before_sample" if j <= i else "no_equal_good"
    c[reason] += 1
    print(cid, dev, a, b, b - a, reason, *v[i - 1], *v[i], *v[j], sep="\t")
print(c)
