"""按源序号和设备核查每个发出的采集批，保留值向量指纹。"""

from pathlib import Path
import csv, sys, gzip, json, hashlib
from collections import Counter

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name
samples = {x[0]: x for x in csv.reader((o / "quality.tsv").open(), delimiter="\t")}
keys = {}
vectors = {}
cols = {}
partial = Counter()
for line in (d / "grab").open():
    if line[:2] not in {"A ", "P ", "V "}:
        continue
    typ, n, v = line.strip().split(" ", 2)
    if n not in samples:
        continue
    if typ == "P":
        dev, t, r, k, q, distinct, mismatch = v.split()
        keys[n] = (dev, k, distinct, mismatch)
        cols[dev, k] = len(k.split(","))
    elif typ == "V":
        partial[n] += 1
    else:
        vectors[n] = v
assert keys.keys() == samples.keys()
with gzip.open(o / "values.tsv.gz", "wt") as f:
    for n, (dev, k, ct, m) in keys.items():
        vec = vectors.get(n)
        print(
            n,
            dev,
            len(set(k.split(","))),
            ct,
            m,
            partial[n],
            len(json.loads(vec)) if vec else "-",
            hashlib.sha256(vec.encode()).hexdigest() if vec else "-",
            sep="\t",
            file=f,
        )
print(
    "points",
    len(cols),
    Counter(cols.values()),
    "vectors",
    len(vectors),
    "mismatch",
    sum(int(x[-1]) for x in keys.values()),
)
