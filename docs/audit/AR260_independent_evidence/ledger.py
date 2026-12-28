"""同候选按 nodeid 去重，保留每次执行、最差状态和上轮对照。"""

import csv
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

root, old, out = map(Path, sys.argv[1:4])
sha = sys.argv[4]
out.mkdir(exist_ok=True)


def table(name, headers, rows):
    with (out / name).open("w") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(headers.split())
        w.writerows(rows)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f, delimiter="\t"))


nodes = defaultdict(list)
inventory = {}
runs = []
times = []
rank = ["PASS", "BLOCKED", "FAIL"]
with gzip.open(out / "events.tsv.gz", "wt") as log:
    for f in sorted(
        (root / "lockednodes").glob("*.json"), key=lambda f: f.stat().st_mtime_ns
    ):
        a = json.loads(f.read_bytes())
        assert a["source"] == sha and a["selected"] == len(a["nodes"])
        runs.append(
            [
                f.stem,
                sha,
                a["exit"],
                a["collection"],
                a["selected"],
                a["elapsed_s"],
                hashlib.sha256(f.read_bytes()).hexdigest(),
            ]
        )
        if a["collection"]:
            if inventory:
                assert inventory == a["nodes"]
            inventory = a["nodes"]
        else:
            for node, status in a["nodes"].items():
                times.append([node, f.stem, status, a["node_seconds"].get(node)])
                nodes[node].append((f.stem, status))
                for e in a["events"].get(node, []):
                    log.write(
                        "\t".join(
                            (
                                node,
                                f.stem,
                                e["phase"],
                                e["state"],
                                hashlib.sha256(e["detail"].encode()).hexdigest(),
                            )
                        )
                        + "\n"
                    )
assert inventory
for node in nodes:
    inventory.setdefault(node, "extra")
status = {
    n: max(
        (s for _, s in nodes[n]),
        key=rank.index,
        default="OUT_OF_SCOPE" if t == "hardware" else "NOT_RUN",
    )
    for n, t in inventory.items()
}
history = {n: ",".join(f"{k}:{s}" for k, s in nodes[n]) for n in inventory}
table(
    "nodes.tsv",
    "nodeid result history latest",
    (
        [n, status[n], history[n], nodes[n][-1][1] if nodes[n] else status[n]]
        for n in sorted(status)
    ),
)
table("runs.tsv", "run sha exit collection selected elapsed_s digest", runs)
table("timings.tsv", "nodeid run result seconds", times)
for name, prior in (
    ("previous95", read(old / "previous95.tsv")),
    ("issues28", read(old / "issues28.tsv")),
    ("issues26", read(old / "issues26.tsv")),
    ("issues29", read(old / "issues29.tsv")),
    ("allprior", read(old / "nodes.tsv")),
    (
        "issues24",
        [x for x in read(old / "nodes.tsv") if x["result"] in ("BLOCKED", "FAIL")],
    ),
):
    rows = [
        [
            x["nodeid"],
            x["result"],
            status.get(x["nodeid"], "NOT_RUN"),
            history.get(x["nodeid"], "") or "-",
        ]
        for x in prior
    ]
    table(name + ".tsv", "nodeid AR250 result history", rows)
    print(name, Counter(x[2] for x in rows))
print(
    "unique",
    len(status),
    "records",
    sum(map(len, nodes.values())),
    "repeated",
    sum(len(v) > 1 for v in nodes.values()),
    "worst",
    Counter(status.values()),
)
