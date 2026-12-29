"""按相同评价目标和时间窗比对两次预览与在线事件。"""

import json, sys, hashlib
from pathlib import Path
from datetime import datetime

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name


def digest(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()


def stamp(t):
    return round(datetime.fromisoformat(t).timestamp() * 1e6)


keys = [
    "target_id",
    "window",
    "rule_id",
    "algorithm_hash",
    "config_hash",
    "task_id",
    "original_verdict",
    "quality",
    "sample_count",
    "expected_count",
    "metrics",
]
by = {}
with (o / "ee.tsv").open("w") as f:
    for a in ["list", "trial", "again"]:
        if not (d / a).is_file():
            continue
        by[a] = {}
        for line in (d / a).open():
            if not line.startswith("{"):
                continue
            v = json.loads(line)
            if v.get("state") in ("FAILED", "WAITING"):
                print(a, v["state"], v.get("reason", "-"), sep="\t", file=f)
            for e in v.get("items", v.get("preview", [])):
                k = (e["target_id"], e["window"]["start"], e["window"]["end"])
                h = digest([e.get(x) for x in keys])
                assert k not in by[a]
                by[a][k] = h
                print(
                    a,
                    *k,
                    e.get("quality"),
                    e.get("original_verdict"),
                    e.get("sample_count"),
                    e.get("expected_count"),
                    h,
                    sep="\t",
                    file=f,
                )
print(
    "events",
    [(a, len(x)) for a, x in by.items()],
    "equal",
    bool(by.get("list")) and all(x == by["list"] for x in by.values()),
)
