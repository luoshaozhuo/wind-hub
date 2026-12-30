"""使用观察端真实返回时间，逐项统计 40 键响应。"""

from pathlib import Path
import collections, gzip, json
from datetime import datetime

d = Path(__file__).parent / "stationa"
a, b = map(lambda n: int((d / n).read_text()), ("BEGIN", "END"))
cnt = collections.Counter()
for line in gzip.open(d / "redis.gz", "rt"):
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
