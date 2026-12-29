import csv
import gzip
import json
import os
from datetime import datetime
from pathlib import Path

w = Path(os.environ["W"])


def stamp(s):
    return round(datetime.fromisoformat(s).timestamp() * 1e9)


def read(p):
    return json.loads(p.read_text())


print(
    "fault paused_ns resumed_ns pause_confirmed_ms observation_ms slot "
    "accepted paired success applied strict missing last_paired_write_during_pause_ms "
    "first_new_strict_after_resume_ms source kafka online cold "
    "final_pending final_flight prefix_next status",
    flush=True,
)
for fault in "nats kafka redis tdengine data-generator collector commander sink gateway-g2".split():
    m = "f" + fault
    d = w / m
    o = w / "pub" / m
    marks = {k: int(v) for k, v in [s.split() for s in (d / "fault").read_text().splitlines()]}
    a = marks["paused"]
    b = marks["resumed"]
    wire = {r[0]: int(r[-2]) for r in csv.reader((o / "paired.tsv").open(), delimiter="\t")}
    cmds = {r[2]: stamp(r[6]) for r in csv.reader((o / "commands.tsv").open(), delimiter="\t")}
    new = [
        int(r[9]) * 1000
        for r in csv.reader(
            gzip.decompress((o / "strict.tsv.gz").read_bytes()).decode().splitlines(),
            delimiter="\t",
        )
        if r[7] == "linked" and cmds[r[1]] > b and wire[r[1]] > b
    ]
    old = [t for t in wire.values() if a <= t < b]
    res = read(o / "result.json")
    rel = read(o / "reliable.json")
    rows = [0] * 4
    for line in gzip.decompress((d / "rows.tsv.gz").read_bytes()).decode().splitlines():
        for i, v in enumerate(line.split()[-4:]):
            rows[i] += int(v)
    offsets = ",".join(x.split(":")[-1] for x in (d / "offsets").read_text().splitlines())
    print(
        fault,
        a,
        b,
        round((marks["resuming"] - a) / 1e6, 3),
        round((marks["observed"] - b) / 1e6, 3),
        *[res.get(k, 0) for k in "slot accepted paired success applied matched missing".split()],
        round((max(old) - a) / 1e6, 3) if old else "-",
        round((min(new) - b) / 1e6, 3) if new else "-",
        *rows,
        rel["pending"],
        rel["flight"],
        offsets,
        "PARTIAL" if new else "INCONCLUSIVE",
    )
