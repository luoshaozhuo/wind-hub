"""Recover strictly projected P/A inputs, leaving other channels unpopulated."""

import gzip, json, sys
from pathlib import Path

d = Path(__file__).parent / "stationa"
x = dict(l.split(None, 1) for l in gzip.open(d / "readbacks.gz", "rt"))
with open(Path(sys.argv[1]) / "grab", "x") as f:
    for l in gzip.open(d / "samples.gz", "rt"):
        n, dev, t, u, q = l.split()
        if n not in x:
            continue
        keys = ["-"] * len(q)
        v = [None] * len(q)
        for k, (i, val) in json.loads(x[n]).items():
            keys[i] = k
            v[i] = val
        print("P", n, dev, t, u, ",".join(keys), q, file=f)
        print("A", n, json.dumps(v, separators=(",", ":")), file=f)
