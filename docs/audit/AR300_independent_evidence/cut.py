"""断供截面与各次 Kafka 读面逐源键核对。"""

import sys, gzip
from collections import Counter
from pathlib import Path

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name
for name in ("initial", "reread"):
    if not (d / name).is_file():
        continue
    keys = {}
    k = Counter()
    for l in (d / name).open():
        if l.startswith("J "):
            _, seq, b, *_ = l.split()
            keys[int(seq)] = b
        if l.startswith("K windhub-history "):
            fields = l.split()
            k[fields[7], fields[6]] += 1
    print(
        name,
        "sources",
        len(keys),
        "targets",
        k.total(),
        "same cut",
        Counter(k[b, lv] for b in keys.values() for lv in ("protocol", "business")),
    )
    with gzip.open(o / (name + ".tsv.gz"), "wt") as f:
        for seq, b in sorted(keys.items()):
            print(seq, b, k[b, "protocol"], k[b, "business"], sep="\t", file=f)
