"""Compare only events returned by both interfaces, preserve differences."""

import collections, json, gzip
from pathlib import Path

root = Path(__file__).parent / "stationa"


def records(n):
    with gzip.open(root / (n + ".gz"), "rt") as f:
        for line in f:
            yield json.loads(line)


def index(values):
    result = {}
    for x in values:
        key = (x["target_id"], x["event_id"])
        assert key not in result
        result[key] = x
    return result


def tally(data):
    print(len(data), collections.Counter(x["effective_verdict"] for x in data.values()))


for delta in ["120", "300", "550"]:
    if not (root / ("list." + delta + ".gz")).exists():
        continue
    online = index(e for row in records("list." + delta) for e in row.get("items", []))
    print(delta, end=" ")
    tally(online)
    if delta == "300":
        trials = [
            r
            for r in records("trial")
            if r.get("method") == "StartReplay" and r["state"] == "COMPLETED"
        ]
        print(
            "read_only",
            len(trials),
            sum(t["completed_segments"] for t in trials),
            sum(t["total_segments"] for t in trials),
        )
        assert all(not t["request"]["persist"] for t in trials)
        preview = index(e for row in trials for e in row.get("preview", []))
        tally(preview)
        print(
            "only_online",
            len(online.keys() - preview.keys()),
            "only_preview",
            len(preview.keys() - online.keys()),
        )
        diff = collections.Counter()
        for k in online.keys() & preview.keys():
            a, b = online[k], preview[k]
            diff.update(f for f in sorted(a.keys() | b.keys()) if a.get(f) != b.get(f))
        print("changed_fields", diff)
