import hashlib
import json
import os
import sqlite3
from pathlib import Path

from scripts.deployment.station_bundle import build

w = Path(os.environ["W"])
for n in (10, 3):
    a = w / f"s{n}"
    if not a.exists():
        build(a, count=n, simulate_remote=True)

    def feedback(mode, a=a):
        return json.loads((a / "candidate" / mode / "manifest.json").read_text())["feedback"]

    reviews = {}
    for m in ["dcems", "em"]:
        f = feedback(m)
        pts = f["points"]
        expected = ["active", "reactive"] + (
            ["inertia_target", "inertia_mode", "reactive_blocked"] if m == "dcems" else []
        )
        assert {(x["device"], x["point"], x["input_register"], x["direction"]) for x in pts} == {
            (f"WTG_SIM{i:02}", "readback_" + k, 100 + 2 * j, "read")
            for j, k in enumerate(expected)
            for i in range(1, n + 1)
        }
        reviews[m] = f["digest"]
    b = w / f"s{n}-reviewed"
    build(b, count=n, simulate_remote=True, feedback_reviews=reviews)
    for m in reviews:
        p = b / "candidate" / m / "configuration.sqlite3"
        rows = (
            sqlite3.connect(p)
            .execute(
                "select gateway_id,json_extract(control,'$.read_stale_after_ms'),count(*) "
                "from task_gateway where enabled=1 group by 1,2"
            )
            .fetchall()
        )
        print(n, m, hashlib.sha256(p.read_bytes()).hexdigest(), reviews[m], rows)
