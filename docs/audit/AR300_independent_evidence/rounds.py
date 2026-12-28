"""按各设备自身槽起点归并独立观察到的 FC04，单位微秒。"""

import sys, csv, gzip
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name


def stamp(v):
    return round(datetime.fromisoformat(v).timestamp() * 1e6)


def read(name):
    for line in (d / name).open():
        if line.startswith("ready"):
            continue
        t, ip, a, b, s, h = line.split()
        if h[14:16] == "04":
            yield (ip, a, b, s, h), int(t) // 1000


peer = dict(read("frames"))
starts = {}
tx = {}
batches = defaultdict(list)
for n, dev, t, r, q in csv.reader((o / "quality.tsv").open(), delimiter="\t"):
    starts[dev] = stamp(t) % 100000
for k, t in read("client"):
    ip, a, b, s, h = k
    if len(h) == 24:
        tx[b, a, h[:4]] = t, peer.get(k), h[16:]
    elif (a, b, h[:4]) in tx:
        port = int(a)
        if port != 15321 and not 15402 <= port <= 15410:
            continue
        dev = "WTG_SIM01" if port == 15321 else "WTG_SIM%02d" % (port - 15400)
        if dev not in starts:
            continue
        sent, received, reg = tx.pop((a, b, h[:4]))
        slot = sent - (sent - starts[dev]) % 100000
        batches[dev, slot].append((sent, received, t, reg))
stats = Counter()
with gzip.open(o / "rounds.tsv.gz", "wt") as f:
    for n, dev, t, r, q in csv.reader((o / "quality.tsv").open(), delimiter="\t"):
        slot = stamp(t)
        z = batches[dev, slot]
        stats[len(z)] += 1
        print(
            n,
            dev,
            len(z),
            z[0][0] - slot if z else "-",
            z[0][1] - slot if z and z[0][1] else "-",
            z[-1][2] - slot if z else "-",
            stamp(r) - slot,
            ",".join(x[3] for x in z),
            sep="\t",
            file=f,
        )
print("FC04", stats)
