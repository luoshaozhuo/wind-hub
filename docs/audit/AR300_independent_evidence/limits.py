"""主窗晚到与客户端首次 FC04 时间差，含独立配额计数。"""

import csv, sys
from pathlib import Path

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name
a, b = [int((d / n).read_text()) for n in ("BEGIN", "END")]


def rows(n):
    return list(csv.reader((o / (n + ".tsv")).open(), delimiter="\t"))


f = rows("fc04")
cpu = [x.split() for x in (d / "cpu").read_text().splitlines()[1:]] if (d / "cpu").exists() else []
with (o / "bottleneck.tsv").open("w") as out:
    for dev, slot, *ms in rows("late"):
        t = int(slot)
        if not a <= t < b:
            continue
        z = [
            x for x in f if x[0] == dev and x[4] == "00000038" and t <= int(x[5]) < t + 200_000_000
        ]
        q = [int(x[5]) for x in cpu if t - 50_000_000 <= int(x[0]) <= t + 200_000_000]
        print(
            dev,
            slot,
            *ms,
            len(z),
            *[round((int(x) - t) / 1e6, 4) if x != "None" else "-" for x in z[0][5:7]]
            if z
            else ["-", "-"],
            max(q) - min(q) if q else "-",
            sep="\t",
            file=out,
        )
