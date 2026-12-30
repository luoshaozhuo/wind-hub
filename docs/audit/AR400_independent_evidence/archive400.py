"""按主窗、执行补查和收尾区分 DG 归档查询。"""

import collections
import os
from pathlib import Path

from audit_lines import lines

d = Path(os.environ["W"]) / "longb"
a, b = [int((d / k).read_text()) for k in ("BEGIN", "END")]
g = collections.defaultdict(list)
for line in lines(d / "dg390"):
    if " _lookup " not in line and " _store " not in line:
        continue
    t, f, ph, *_ = line.split()
    t = int(t)
    if ph == "start":
        start = t
    else:
        g["main" if a <= start < b else "outside", f].append(t - start)
for k, v in g.items():
    v.sort()
    print(*k, len(v), v[len(v) // 2], v[int(len(v) * 0.99)], v[-1])
