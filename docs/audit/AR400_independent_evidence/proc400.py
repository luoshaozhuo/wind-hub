"""每分钟读取进程、文件和 Commander 队列快照。"""

import json
import sqlite3
import sys
import time
from pathlib import Path

p = Path("/proc/1")
o = {
    "time": time.time_ns(),
    "role": sys.argv[1],
    "threads": len(list((p / "task").iterdir())),
    "fd": len(list((p / "fd").iterdir())),
}
for n in ("smaps_rollup", "io"):
    try:
        for line in (p / n).read_text().splitlines():
            k, _, v = line.partition(":")
            if k in ("Rss", "Pss", "Anonymous", "Pss_File", "write_bytes", "read_bytes"):
                o[k] = int(v.split()[0])
    except PermissionError:
        o[n] = "denied"
if sys.argv[1] == "commander":
    db = Path("/app/data/commander/events.db")
    o["files"] = {x.name: x.stat().st_size for x in db.parent.glob("events.db*")}
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as c:
        (o["total"],) = c.execute("select count(*) from command_events").fetchone()
        o["pending"], o["oldest_ms"] = c.execute(
            "select count(*),min(at_ms) from command_events where published_ms is null"
        ).fetchone()
print(json.dumps(o))
