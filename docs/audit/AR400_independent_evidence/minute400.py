"""按采样时间联结累计计数、数据库只读快照和独立消费端。"""

import collections
import json
from pathlib import Path

from audit_lines import lines

p = Path(__file__).parent / "longb"
audit = [json.loads(x) for x in lines(p / "audit400")]
js = [x.split() for x in lines(p / "audit-stream.log") if " COMMAND_AUDIT " in x]
last = collections.Counter()
prev = None
print(
    "ns generated persisted db pending oldest_ms query_batches rows_fetched "
    "max_batch requests ack marked ack_avg_us retry failures deleted alive "
    "js_unique js_repeat rate db_bytes wal_bytes rss_kib written_bytes"
)
for line in lines(p / "proc.jsonl"):
    r = json.loads(line)
    if r["role"] != "commander":
        continue
    t = r["time"]
    _, v = min(audit, key=lambda x: abs(x[0] - t))
    z = collections.Counter(v) - last
    _, _, _, _, _, _, unique, dup = min(js, key=lambda x: abs(int(x[0]) - t))
    sizes = {int(k[6:]): n for k, n in z.items() if k.startswith("batch_")}
    age = round(t / 1e6 - r["oldest_ms"]) if r["oldest_ms"] else 0
    rate = round(z["publish"] * 1e9 / (t - prev), 2) if prev else "-"
    print(
        t,
        z["_add"],
        z["persisted"],
        r["total"],
        r["pending"],
        age,
        z["pending_events"],
        sum(a * b for a, b in sizes.items()),
        max(sizes, default=0),
        z["send"],
        z["publish"],
        z["mark_published"],
        round(z["ack_ns"] / max(1, z["publish"]) / 1000, 2),
        z["retry"],
        z["record_publish_failure"],
        z["deleted"],
        v.get("alive"),
        unique,
        dup,
        rate,
        r["files"]["events.db"],
        r["files"].get("events.db-wal", 0),
        r.get("Rss"),
        r.get("write_bytes"),
    )
    prev = t
    last = collections.Counter(v)
