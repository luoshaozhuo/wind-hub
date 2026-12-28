"""比较同一主窗实际读取的源、Kafka 和 TD 微秒时间集合。"""

import collections
import datetime
import sys
from itertools import chain
from pathlib import Path

d = Path(sys.argv[1])
left, right = [int((d / k).read_text()) // 1000 for k in ("BEGIN", "END")]


def stamp(s):
    return round(datetime.datetime.fromisoformat(s).timestamp() * 1e6)


streams = collections.defaultdict(set)

for line in chain((d / "grab").open(), (d / "reread").open()):
    if line.startswith("P "):
        a = line.split()
        streams["source", a[2]].add(stamp(a[3]))
    if line.startswith("K "):
        a = line.split()
        streams["kafka-" + a[6], a[5]].add(stamp(a[8]))
for line in (d / "history.out").open():
    if line.startswith("td "):
        _, dev, level, t, q = line.split()
        streams["td-" + level, dev].add(int(t))
for (level, dev), ts in sorted(streams.items()):
    if not dev.startswith("WTG_SIM"):
        continue
    src = {t for t in streams["source", dev] if left <= t < right}
    observed = sorted(t for t in ts if left <= t < right)
    print(
        level,
        dev,
        len(observed),
        len(src - set(observed)),
        len(set(observed) - src),
        max((b - a for a, b in zip(observed, observed[1:], strict=False)), default=0),
        sep="\t",
    )
