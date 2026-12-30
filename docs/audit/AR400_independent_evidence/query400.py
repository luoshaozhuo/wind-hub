"""只读核对 Commander 实际查询计划、发布状态和持久化错误码。"""

import ast
import inspect
import json
import sqlite3
import sys
import textwrap
import time
from pathlib import Path

from commander.infrastructure.persistence.event_repository import EventRepository

db = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True)
db.execute("PRAGMA query_only=ON")
print(
    "rows,marked,pending,oldest",
    db.execute(
        "select count(*),count(published_ms),sum(published_ms is null),min(case when "
        "published_ms is null then at_ms end) from command_events"
    ).fetchone(),
)
for method in (EventRepository.pending_events, EventRepository.mark_published):
    for node in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(method)))):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and "command_events" in node.value
        ):
            sql = node.value
            print(
                method.__name__,
                db.execute(
                    "EXPLAIN QUERY PLAN " + sql, (99,) if sql.startswith("SELECT") else (0, "")
                ).fetchall(),
            )
            if sql.startswith("SELECT"):
                for _i in range(3):
                    t = time.monotonic()
                    rows = db.execute(sql, (99,)).fetchall()
                    print("read", len(rows), "ms", round(1000 * (time.monotonic() - t), 3))
print(
    "terminal",
    db.execute(
        "select state,count(*) from command_events where event_kind='COMPLETED' group by state"
    ).fetchall(),
)
for (x,) in db.execute(
    "select payload from command_events where event_kind='COMPLETED' and state!='SUCCEEDED'"
):
    e = json.loads(x)
    print("failure", e["command_id"], e["state"], e.get("error_code"), e["occurred_at"])
