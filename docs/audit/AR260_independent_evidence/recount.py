"""只读联结两轮覆盖和超时、物理时序和旧责任，分别保留分母。"""

import csv, gzip, collections, json, sys
from pathlib import Path

root = Path(__file__).parent
old = Path(sys.argv[1])


def rows(filename):
    with gzip.open(filename, "rt") as f:
        yield from csv.reader(f, delimiter="\t")


for name, p in [("AR250", old), ("AR260", root)]:
    a = list(rows(p / "A/commands.tsv.gz"))
    print(
        name, len(a), collections.Counter((r[8], r[3]) for r in a if r[6] == "UNKNOWN")
    )
    x = collections.Counter((r[8], r[9]) for r in rows(p / "offline-td/keys.tsv.gz"))
    print(name, "offline", x)
    print(
        name,
        "1050",
        collections.Counter(
            (r["send_kw"], r["pfr_active"])
            for r in json.loads((p / "A/station.log").read_text())["adopted_1050"]
        ),
    )
    for t in sorted(p.glob("trialten*/all.tsv.gz")):
        print(
            t.parent.name,
            collections.Counter((r[7], r[9], r[10]) for r in rows(t) if r[0] == "main"),
        )
    c = collections.Counter(
        (r["result"], r["latest"])
        for r in csv.DictReader((p / "nodes.tsv").open(), delimiter="\t")
    )
    print(name, c)
for s in "AB":
    groups = collections.defaultdict(list)
    for r in rows(root / s / "execution.tsv.gz"):
        groups[tuple(r[i] for i in (1, 2, 6, 7))].append(r)
    for k, v in groups.items():
        if any(float(x[9]) != float(x[10]) for x in v):
            print("step difference", s, k, [(x[0], x[9], x[10]) for x in v])
