"""各自按 Commander 和 DG 的来源时限核对，时间戳单位纳秒。"""

import collections
import csv
import gzip
import os
import sys
from datetime import datetime
from pathlib import Path

from audit_lines import lines

root = Path(__file__).parent
w = Path(os.environ["W"])
for m in sys.argv[1:]:
    p = w / "pub" / m
    with gzip.open(p / "plan.tsv.gz", "rt") as f:
        plan = {line.split()[6] for line in f}
    expiry = {
        r[0]: round(datetime.fromisoformat(r[4]).timestamp() * 1e6) * 1000
        for r in csv.reader(lines(p / "match.tsv"), delimiter="\t")
        if r[0] in plan
    }
    count = collections.Counter()
    with gzip.open(root / m / "late.gz", "wt") as out:
        for line in lines(p / "chain.tsv.gz"):
            r = line.split()
            k = r[0]
            if k not in expiry:
                continue
            cm = expiry[k]
            dg = int(r[7])
            install = int(r[9])
            wire = int(r[2])
            count["wire_ge_cm"] += wire >= cm
            count["install_ge_cm"] += install >= cm
            count["install_ge_dg"] += bool(install and dg and install >= dg)
            if wire >= cm or install >= cm or install and dg and install >= dg:
                print(k, cm, wire, dg, install, file=out)
    print(m, *count.values())
