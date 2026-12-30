"""区分明确拒绝、DG 无安装记录和 Commander 终态。"""

import collections
import csv
import gzip
import os
from datetime import datetime
from pathlib import Path

from audit_lines import lines

base = Path(os.environ["W"])
d = base / "fault"
p = base / "pub/fault"
a, b = map(int, (d / "inject").read_text().split())


def ns(x):
    return round(datetime.fromisoformat(x).timestamp() * 1e6) * 1000


def rows(n):
    with gzip.open(p / n, "rt") if n.endswith(".gz") else open(p / n) as f:
        yield from csv.reader(f, delimiter="\t")


commands = {r[2]: r for r in rows("commands.tsv") if r[0] == "main"}
match = {r[0]: r[2] for r in rows("match.tsv")}
strict = {r[1]: r for r in rows("strict.tsv.gz")}
chain = {r[0]: r for r in rows("chain.tsv.gz")}
post = [k for k, x in commands.items() if ns(x[6]) >= b]
reject = [k for k, x in commands.items() if x[8] == "FAILED"]
print("chmod", a, b, "main_end", int((d / "END").read_text()))
print(
    "store",
    next(line.strip() for line in lines(d / "dg390") if "_store start" in line),
    next(line.strip() for line in lines(d / "dg390") if "_store end" in line),
)
print(
    "failed",
    len(reject),
    min(ns(commands[k][7]) for k in reject),
    max(ns(commands[k][7]) for k in reject),
)
assert all(
    commands[k][9:12] == ["CONFIRMED_FAILURE", "UNKNOWN", "0"] and not int(chain[k][9])
    for k in reject
)
print("post", len(post), collections.Counter(strict[k][7] for k in post))
for n, values in [
    ("accepted", [ns(commands[k][6]) for k in post]),
    ("wire", [int(chain[k][2]) for k in post]),
    ("reply", [int(chain[k][3]) for k in post]),
    ("installed", [int(chain[k][9]) for k in post]),
    ("strict", [int(strict[k][9]) * 1000 for k in post if strict[k][7] == "linked"]),
]:
    print(n, min(values), max(values))
with gzip.open(Path(__file__).parent / "fault/rejected.tsv.gz", "wt") as f:
    for k in reject:
        print(k, match[k], *chain[k][4:10], file=f)
with gzip.open(Path(__file__).parent / "fault/exceptions_fc16.gz", "wt") as f:
    for line in lines(d / "frames"):
        r = line.split()
        if len(r) == 6 and r[-1][14:16] == "90":
            print(r[0], *r[2:], file=f)
