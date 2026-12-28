"""按源设备和微秒时标拆分首次与再次截面，保存真实损失日志中的累计值。"""

import re
import sys
from datetime import datetime
from pathlib import Path

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name
with (o / "loss.tsv").open("w") as out:
    for line in (d / "sink.log").open():
        m = re.search(r"history loss reason=(\w+) count=(\d+) device=(\w+) sample=([\w.-]+)", line)
        if m:
            print(line.split()[0], *m.groups(), sep="\t", file=out)


def micros(t):
    return round(datetime.fromisoformat(t).timestamp() * 1e6)


if d.name == "final":
    src = {}
    with (o / "quality.tsv").open() as f:
        for line in f:
            seq, dev, t, _, quality = line.split()
            src[dev, micros(t)] = [seq, quality.count("g")] + [0] * 8
    for ix, (a, b) in enumerate([("grab", "history.out"), ("grab2", "history2.out")]):
        for line in (d / a).open():
            if not line.startswith("K "):
                continue
            fields = line.split()
            k = (fields[5], micros(fields[8]))
            if k in src:
                src[k][2 + ix * 4 + int(fields[6] == "business")] += 1
        for line in (d / b).open():
            if not line.startswith("td "):
                continue
            _, dev, level, t, _ = line.split()
            k = (dev, int(t))
            if k in src:
                src[k][4 + ix * 4 + int(level == "business")] += 1
    with (o / "slot_path.tsv").open("w") as out:
        for k, v in sorted(src.items()):
            print(*k, *v, sep="\t", file=out)
    print("matched", *[sum(row[i] for row in src.values()) for i in range(2, 10)])
