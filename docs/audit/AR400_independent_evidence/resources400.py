"""核对主要进程主窗限流增量和 DG 查询探针。"""

import json
from collections import defaultdict
from pathlib import Path

from audit_lines import lines

p = Path(__file__).parent / "longb"
roles = dict(x.split() for x in lines(p / "roles"))
c = defaultdict(list)
for line in lines(p / "resource"):
    x = line.split()
    if x[0] == "@":
        stamp = int(x[1])
    elif x[0] in roles and stamp <= int((p / "END").read_text()):
        c[roles[x[0]]].append([int(i) for i in x[1:]])
for k, v in sorted(c.items()):
    print(k, len(v), v[-1][-2] - v[0][-2], v[-1][-1] - v[0][-1], max(x[1] * 4 for x in v))
events = [json.loads(lin) for lin in lines(p / "audit400")]
print("max_unflushed_observed", max(v.get("_add", 0) - v.get("persisted", 0) for _, v in events))
print("end", {k: v for k, v in events[-1][1].items() if not k.startswith("batch_")})
