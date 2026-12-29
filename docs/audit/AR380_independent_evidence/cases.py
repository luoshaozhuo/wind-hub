import csv
import gzip
import json
import os
from pathlib import Path

w = Path(os.environ["W"])
for m in ["cold1", "cold3", "healthy1", "healthy3", "eewide", "eevalid"]:
    o = w / "pub" / m
    plan = {
        r[6]: r
        for r in csv.reader(
            gzip.decompress((o / "plan.tsv.gz").read_bytes()).decode().splitlines(), delimiter="\t"
        )
    }
    chain = {
        r[0]: r
        for r in csv.reader(
            gzip.decompress((o / "chain.tsv.gz").read_bytes()).decode().splitlines(), delimiter="\t"
        )
    }
    for line in (o / "exceptions.jsonl").read_text().splitlines():
        row = json.loads(line)
        cid = row["command"][2]
        if cid not in plan:
            continue
        print(
            m,
            plan[cid][0],
            *plan[cid][3:5],
            cid,
            row["reason"],
            *row["window"],
            *chain[cid][2:13],
            ",".join(str(v[0]) for v in row["within"]) or "-",
            row["after"][0][0] if row["after"] else "-",
            sep="\t",
        )
