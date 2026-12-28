"""从脱敏证据独立重算主窗控制、异常点及按采集时刻的 PFR 同期状态。"""

from collections import Counter, defaultdict
from pathlib import Path
import bisect, csv, gzip, json

root = Path(__file__).parent


def rows(p):
    with gzip.open(p, "rt") as f:
        yield from csv.reader(f, delimiter="\t")


a = root / "A"
base = json.loads((a / "summary.json").read_text())["start_ns"]
signals = defaultdict(list)
for _, _, device, point, ns, v, q in rows(a / "inputs.tsv.gz"):
    if device == "FAST01" and point in ("pfr_active", "pfr_target", "pfr_event_id") and q == "good":
        signals[point].append(((int(ns) - base) / 1e9, v))
for seq in signals.values():
    seq.sort()
data = list(rows(a / "adoption.tsv.gz"))[1:]
print("adoption", len(data), Counter((r[1], r[5]) for r in data if r[1] != r[5]))
for r in data:
    if r[5] != "1050" or r[9] != "1650":
        continue
    t = float(r[0])
    matching = {}
    for k, s in signals.items():
        i = bisect.bisect_right(s, t, key=lambda x: x[0]) - 1
        matching[k] = s[i] if i >= 0 and t - s[i][0] <= 0.1 else None
    print("1050/1650", t, matching)
for s in ("A", "B"):
    d = root / s
    quality = Counter()
    bad = Counter()
    for _, dev, point, t, _, v, q in rows(d / "values.tsv.gz"):
        quality[q] += 1
        if q != "good":
            bad[dev, t] += 1
    print(s, quality, bad.most_common(8))
    assert sum(quality.values()) == 1788000
    print(s, "archive", Counter(tuple(r[3:]) for r in rows(d / "archive-keys.tsv.gz")))
for s in ("inside", "pfr", "inr", "pvr"):
    values = defaultdict(list)
    for t, src, k, x, y in rows(root / s / "targets.tsv.gz"):
        values[k].append(float(y))
    print(s, [(k, len(v), min(v), max(v)) for k, v in values.items()])
for p in sorted(root.glob("trial*/join.tsv.gz")):
    entries = list(rows(p))[1:]
    print(
        p.parent.name,
        Counter(r[2] for r in entries if r[1] == "main" and r[10] == "TIMEOUT"),
        Counter(r[12] for r in entries if r[1] == "main" and r[10] == "TIMEOUT"),
    )
