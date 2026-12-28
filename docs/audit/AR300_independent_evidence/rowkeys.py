"""独立对全部来源和 TDengine 实际行键做差，不要求 Kafka 同时读完。"""

import gzip
import sys
from collections import Counter
from pathlib import Path

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name
td = Counter()
meta = set()
for s in (d / "history.out").open():
    t = s.split()
    if t[0] == "td":
        td[tuple(t[1:4])] += 1
    if t[0] == "metadata":
        meta.add(tuple(t[1:]))
with gzip.open(o / "records.tsv.gz", "rt") as f, gzip.open(o / "source_rows.tsv.gz", "wt") as g:
    for line in f:
        _, seq, dev, t, _, _, lv, k = line.split()
        key = (dev, lv, str(round(int(t) / 1000)))
        print(seq, lv, k, td[key], sep="\t", file=g)
        td[key] -= 1
print("missing", sum((-td).values()), "extra", sum((+td).values()), "meta", len(meta))
