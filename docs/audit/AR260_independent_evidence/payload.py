"""逐键保留源帧与目标消息原始字节摘要，重启前后检查同键同值。"""

import csv, gzip, sys
from collections import Counter, defaultdict
from pathlib import Path

d, out = map(Path, sys.argv[1:])
out.mkdir(exist_ok=True)
paths = [d / "grab"] if (d / "grab").exists() else [d / "B/reread", d / "cold/reread"]
previous = {}
for path in paths:
    data = defaultdict(list)
    for line in path.open():
        if line.startswith("J "):
            _, seq, b, sub, h = line.split()
            data[b, "JS", sub].append((seq, h))
        if line.startswith("K "):
            _, topic, p, i, h, dev, level, b, t, epoch, key = line.split()
            data[b, topic, level].append((p + "@" + i, h))
    print(
        path.parent.name,
        Counter((k[1], len(v), len(set(h for _, h in v))) for k, v in data.items()),
    )
    if previous:
        print(
            "missing",
            len(previous.keys() - data.keys()),
            "changed",
            sum(previous[k] != data[k] for k in previous.keys() & data.keys()),
            "added",
            len(data.keys() - previous.keys()),
        )
    previous = data
    with gzip.open(out / (path.parent.name + "-hashes.tsv.gz"), "wt") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        for k, v in sorted(data.items()):
            for record in v:
                w.writerow((*k, *record))
