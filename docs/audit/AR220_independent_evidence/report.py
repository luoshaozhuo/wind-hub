"""按运行目录绑定 SHA、镜像、配置和系统两轮独立判定。"""

import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

root, out = map(Path, sys.argv[1:3])
sha = sys.argv[3]


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def table(name, header, items):
    with (out / (name + ".tsv")).open("w") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(header.split())
        w.writerows(items)


def read(name):
    with (out / (name + ".tsv")).open() as f:
        return list(csv.DictReader(f, delimiter="\t"))


runs = read("runs")
by = {}
images = []
for kind in ("tech", "formal", "release", "release2"):
    ledger = root / "gates" / (kind + ".ledger")
    events = [line.split("\t") for line in ledger.read_text().splitlines()]
    paths = (root / "gates" / (kind + ".paths")).read_text().splitlines()
    by[kind] = {}
    for path in paths:
        for f in Path(path).rglob("*.json"):
            if f.name in ("em-commander.json", "ctrl08-ingress.json") and kind in (
                "tech",
                "formal",
            ):
                (out / kind).mkdir(exist_ok=True)
                a = json.loads(f.read_text())
                if f.name.startswith("ctrl"):
                    print(kind, list(a))
                (out / kind / f.name).write_text(json.dumps(a, indent=2))
            if not re.match(r"(int|d12)-.*\.json$", f.name):
                continue
            a = json.loads(f.read_bytes())
            if "source_sha" not in a or "roles" not in a:
                continue
            assert a["source_sha"] == sha
            for role, row in a["roles"].items():
                images.append(
                    [
                        kind,
                        sha,
                        a["run_id"],
                        role,
                        row.get("container"),
                        row.get("image_id"),
                        row.get("project"),
                        a.get("config_hash"),
                        digest(f),
                    ]
                )
    start = int(events[0][0])
    end = int(events[-1][0])
    for row in runs:
        key = row["run"]
        if not key[0].isdigit() or row["collection"] == "True":
            continue
        until = int(key.split("-")[-1])
        if not start <= until <= end + 10000000000:
            continue
        data = json.loads((root / "union" / "lockednodes" / (key + ".json")).read_text())
        by[kind].update(data["nodes"])
    print(kind, len(events), Counter(by[kind].values()))
    table(
        kind + "-gate",
        "time_ns nodeid phase pytest verdict",
        ([t, n, p, s, by[kind].get(n, "MISSING")] for t, n, p, s in events),
    )
table("supply", "gate sha run role container image project config digest", images)
for name in ("previous95", "issues28", "nodes"):
    history = read(name)
    fields = [x for x in history[0] if x not in by]
    table(
        name,
        " ".join(fields + list(by)),
        (
            [row[x] for x in fields] + [v.get(row["nodeid"], "-") for v in by.values()]
            for row in history
        ),
    )
items = []
for path in sorted((root / "last").glob("m-*.log")) + [root / "web-recheck.log"]:
    text = path.read_text()
    metrics = dict(re.findall(r"^MODULE_(\w+) = (\w+)", text, re.M))
    items.append(
        [
            path.stem,
            *[
                metrics.get(k, "?")
                for k in (
                    "DESIGN_COMPLIANCE",
                    "STATIC_CHECK",
                    "TEST",
                    "ADAPTER_VERIFICATION",
                    "ACCEPTANCE",
                )
            ],
            digest(path),
        ]
    )
table("modules", "module design static test adapter acceptance sha256", items)
with (out / "gates.log").open("w") as f:
    for name in by:
        path = root / (name + ".log")
        print(name, digest(path), file=f)
        for line in path.read_text().splitlines():
            if re.match(
                r"^(?:\[(?:PASS|FAIL|BLOCKED)\] [a-z0-9-]+(?:$|: \{.tests)"
                r"|[A-Z_]+ = |GATE RESULT: )",
                line,
            ):
                print(line[:190], file=f)
