"""验证故障和长窗的物理键差集、EE 预览、切换边界及实际分母。"""

import ast
import gzip
import json
import tarfile
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent
for scene in ["eevalid", "eewide"]:
    d = json.loads((root / scene / "ee.json").read_text())
    assert d["1"] == d["4"] == d["6"] and len(d["1"]) == 3
    for n, state in zip(
        ["2", "3", "5"],
        ["PARTIAL", "COMPLETED", "FAILED"] if scene == "eevalid" else ["FAILED"] * 3,
        strict=False,
    ):
        assert [r["state"] for r in d[n]] == [state] * 3
    if scene == "eevalid":
        for a, b in zip(d["2"], d["3"], strict=True):
            assert a["completed_segments"] == 1 and a["total_segments"] == 2

            def stable(x):
                return {k: v for k, v in x.items() if k not in {"batch_id", "computed_at"}}

            assert len(a["preview"]) == 2 and list(map(stable, a["preview"])) == list(
                map(stable, b["preview"])
            )
    print(scene, "facts unchanged")
for p in sorted(root.glob("*/rows.tsv.gz")):
    c = Counter()
    with gzip.open(p, "rt") as f:
        for line in f:
            dev, level, t, seq, part, off, s, k, h, r = line.split()
            assert s == h == r == "1"
            c["source"] += 1
            c["extra"] += int(k) - 1
            assert int(k) == 1 or (
                p.parent.name == "fkafka" and seq in {"4913", "5430"} and int(k) == 2
            )
    print(p.parent.name, dict(c))
for p in sorted(root.glob("reentry*.tar.gz")):
    with tarfile.open(p) as t:
        lines = t.extractfile(p.name.split(".")[0] + "/boundary.log").read().decode().splitlines()
        plan = next(line for line in lines if line.startswith("plan "))
        x = ast.literal_eval(plan[plan.index("{") : plan.index("}") + 1])
        assert int(plan.split()[1]) < x["begin_ns"]
        replies = [json.loads(line[8:]) for line in lines if line.startswith("receipt ")]
        assert [r["slot"] for r in replies] == [30, 60]
        for r in replies:
            s = r["slot"]
            assert (
                x["begin_ns"] + s * 200000000
                <= r["sent_ns"]
                <= r["returned_ns"]
                < r["due_ns"]
                == x["first_due_ns"] + s * 200000000
            )
            print(p.name, s, r["request_id"], r["due_ns"] - r["returned_ns"])
with gzip.open(root / "generation.tsv.gz", "rt") as f:
    print("DG", Counter(row.split()[3] for row in f))
with gzip.open(root / "capacity.tsv.gz", "rt") as f:
    print("Commander", Counter(row.split()[4] for row in f))
