"""使用观察端真实返回时间，逐项统计 40 键响应。"""

import collections
import json
from datetime import datetime
from pathlib import Path

from audit_lines import lines

d = Path(__file__).parent / "stationa"
a, b = (int((d / n).read_text()) for n in ("BEGIN", "END"))
cnt = collections.Counter()
for line in lines(d / "redis.gz"):
    t, u, data = line.split(" ", 2)
    if not a <= int(t) < b:
        continue
    rows = json.loads(data)
    assert len(rows) == 40
    cnt["calls"] += 1
    cnt["nil_calls"] += None in rows
    for x in rows:
        if not x:
            cnt["NIL"] += 1
            continue
        cnt[x[2]] += 1
        cnt["age_ge500ms"] += int(u) - datetime.fromisoformat(x[0]).timestamp() * 1e9 >= 500000000
print(cnt)
