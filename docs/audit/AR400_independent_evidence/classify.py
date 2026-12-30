"""未严格命中的互斥主分类，同值时序另列。"""

import collections
import gzip
import json
import struct
from pathlib import Path

from audit_lines import lines

root = Path(__file__).parent
for f in sorted(root.glob("*/exceptions.jsonl.gz")):
    d = f.parent
    with gzip.open(d / "outputs.gz", "rt") as src:
        evidence = {r[0]: r[1:] for r in map(str.split, src)}
    totals = collections.Counter()
    with gzip.open(d / "classes.gz", "wt") as dst:
        for line in lines(f):
            x = json.loads(line)
            r = x["command"]
            v = evidence.get(r[2])
            w = x["within"]
            if r[8] != "SUCCEEDED":
                kind = r[8]
            elif r[10] != "APPLIED":
                kind = r[10]
            elif v and v[1] == "0":
                kind = "no_batch"
            elif not w:
                kind = "empty"
            elif all(z[3] != "g" for z in w):
                kind = "quality"
            elif v and max(z[0] for z in w) * 1000 < int(v[5]):
                kind = "before_commit_observation"
            elif any(
                z[3] == "g"
                and z[2] is not None
                and struct.pack(">f", z[2]) != struct.pack(">f", float(r[5]))
                for z in w
            ):
                kind = "different"
            else:
                kind = "unresolved"
            totals[kind] += 1
            same_late = any(
                z[3] == "g"
                and z[2] is not None
                and struct.pack(">f", z[2]) == struct.pack(">f", float(r[5]))
                for z in x["after"]
            )
            print(r[2], r[3], r[4], kind, x["window"][1] - x["window"][0], int(same_late), file=dst)
    print(d.name, dict(totals))
