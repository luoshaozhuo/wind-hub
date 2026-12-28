"""只在相同来源时间和同一个样本键比较两个出口及物理行。"""

import sys, collections, csv
from pathlib import Path
from datetime import datetime


def us(s):
    return round(datetime.fromisoformat(s).timestamp() * 1e6)


d = Path(sys.argv[1])
o = Path(__file__).parent / d.name
suffix = "2" if (d / "grab2").exists() else ""
a, b = [int((d / n).read_text()) // 1000 for n in ["BEGIN", "END"]]
sources = {}
target = collections.defaultdict(list)
meta = set()
td = collections.defaultdict(set)
for line in (d / ("grab" + suffix)).open():
    if line.startswith("J "):
        _, n, k, *_ = line.split()
        sources[n] = k
    if line.startswith("P "):
        _, n, dev, t, *_ = line.split()
        if dev.startswith("WTG_SIM"):
            td["source", dev].add(us(t))
    if line.startswith("K windhub-history "):
        _, topic, part, off, k, dev, lev, h, t, _, rid = line.split()
        if dev.startswith("WTG_SIM"):
            target[h, lev].append((rid, k, topic, part, off))
for line in (d / ("history" + suffix + ".out")).open():
    if line.startswith("metadata "):
        meta.add(tuple(line.split()[1:]))
    if line.startswith("td "):
        _, dev, lev, t, q = line.split()
        td[lev, dev].add(int(t))
with (o / "history.tsv").open("w") as f:
    for lev in ["business", "protocol"]:
        stat = collections.Counter()
        for n, dev, t, *_ in csv.reader((o / "quality.tsv").open(), delimiter="\t"):
            hits = target[sources[n], lev]
            stat[len(hits), sum(x in meta for x in hits), us(t) in td[lev, dev]] += 1
        for key, v in stat.items():
            print(lev, *key, v, sep="\t", file=f)
    if (o / "ee.tsv").exists():
        for row in csv.reader((o / "ee.tsv").open(), delimiter="\t"):
            if len(row) < 4:
                continue
            op, dev, start, end, *_ = row
            if op != "trial":
                continue
            for lev in ["source", "protocol", "business"]:
                ts = sorted(
                    t for t in td[lev, dev] if us(start) - 30000000 <= t <= us(end) + 30000000
                )
                if ts:
                    print(
                        "EE",
                        dev,
                        lev,
                        len(ts),
                        us(start) - ts[0],
                        ts[-1] - us(end),
                        max((y - x for x, y in zip(ts, ts[1:])), default=0),
                        sep="\t",
                        file=f,
                    )
