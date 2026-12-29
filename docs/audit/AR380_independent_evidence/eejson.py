import json
import os
from pathlib import Path

w = Path(os.environ["W"])
for m in ["eevalid", "eewide"]:
    records = {}
    for n in range(1, 7):
        items = []
        for line in (w / m / f"ee.{n}").read_text().splitlines():
            if not line.startswith("{"):
                continue
            r = json.loads(line)
            if "items" in r:
                items.append({k: r[k] for k in ["items", "total", "coverage"]})
            if r.get("state") in ["FAILED", "COMPLETED", "PARTIAL"]:
                items.append(
                    {
                        k: r[k]
                        for k in [
                            "state",
                            "reason",
                            "total_segments",
                            "completed_segments",
                            "preview",
                            "written",
                            "removed",
                        ]
                        if k in r
                    }
                )
        records[n] = items
    assert records[1] == records[4] == records[6]
    (w / "out" / m / "ee.json").write_text(json.dumps(records, ensure_ascii=False, indent=1) + "\n")
