"""由逐项记录复算统计；不把同值回读当作因果证明。"""

import csv, json, struct
from pathlib import Path
from collections import Counter
from datetime import datetime

p = Path(__file__).parent


def stamp(x):
    return round(datetime.fromisoformat(x).timestamp() * 1e6)


def rows(f):
    return list(csv.reader(f.open(), delimiter="\t"))


def fl(x):
    return struct.pack(">f", float(x))


for i in range(1, 11):
    a = [json.loads(x) for x in (p / f"em{i}.jsonl").read_text().splitlines()]
    b = max(x[1] for x in a if x[2:4] == ["accept", "ControlInput"])
    c = min(x[1] for x in a if x[1] > b and x[2:5] == ["tick_target", "p", "900.0"])
    d = min((x[1] for x in a if x[1] > c and x[2:4] == ["cycle", "SUBMITTED"]), default=None)
    print("EM", i, round((c - b) / 1e6, 3), round((d - b) / 1e6, 3) if d else "missing")
for path in sorted(p.glob("*/commands.tsv")):
    root = path.parent
    if not (root / "paired.tsv").exists():
        continue
    start = int((root / "BEGIN").read_text()) // 1000
    end = int((root / "END").read_text()) // 1000
    q = rows(root / "quality.tsv")
    count = Counter((x[1], (stamp(x[2]) - start) // 100000) for x in q)
    print(
        root.name,
        "slots",
        len(q),
        len(count),
        "bad",
        sum(x[4] != "g" * 75 for x in q),
        "late",
        len(rows(root / "late.tsv")),
        "max_us",
        max((stamp(x[3]) - stamp(x[2]) for x in q), default=0),
    )
    by = {x[0]: x for x in rows(root / "match.tsv")}
    pair = {x[0]: x for x in rows(root / "paired.tsv")}
    stats = Counter()
    times = []
    for phase, r, c, dev, pt, v, t, u, s, ack, model, step, g in rows(path):
        m = by[c]
        x = pair.get(c)
        stats[phase, s, model, bool(x), m[6] != "None" and fl(m[6]) == fl(v)] += 1
        if x:
            times.append(
                (
                    int(x[-2]) // 1000 - stamp(t),
                    int(x[-1]) // 1000 - stamp(t),
                    stamp(u) - stamp(t),
                    int(x[-2]) // 1000 - stamp(m[4]),
                )
            )
    print(stats, "max_us", list(map(max, zip(*times))))
