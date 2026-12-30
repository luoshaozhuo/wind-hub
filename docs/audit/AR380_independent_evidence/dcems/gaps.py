"""Correlate Redis gaps against collector, runtime and cgroup observations."""

import os, json, collections, gzip
from pathlib import Path
from datetime import datetime

d = Path(os.environ["D"])
o = Path(__file__).parent / "stationa"
a, b = [int((d / k).read_text()) for k in ("BEGIN", "END")]
windows = []
batches = {}
samples = collections.defaultdict(list)
for l in open(d / "redis.obs"):
    t, u, data = l.split(" ", 2)
    t = int(t)
    if not a <= t < b:
        continue
    x = json.loads(data)
    if any(
        not v
        or v[2] != "good"
        or int(u) - datetime.fromisoformat(v[0]).timestamp() * 1e9 >= 500000000
        for v in x
    ):
        if not windows or windows[-1][1] < t - 1000000000:
            windows.append([t - 1000000000, t + 1000000000])
        windows[-1][1] = t + 1000000000


def select(t):
    return any(left <= t <= right for left, right in windows)


for path in ("collector.clock", "sink.clock", "sink.schedule"):
    with gzip.open(o / (path + ".gz"), "wt") as out:
        for l in open(d / path):
            t = int(l.split(" ", 1)[0])
            if select(t):
                out.write(l)
for left, right in windows:
    print("window", left, right)
    for path in ("collector.clock", "sink.clock", "sink.schedule"):
        r = [
            l.split()
            for l in gzip.open(o / (path + ".gz"), "rt")
            if left <= int(l.split()[0]) <= right
        ]
        if path == "sink.schedule":
            print(
                "throttled periods/us", int(r[-1][6]) - int(r[0][6]), int(r[-1][7]) - int(r[0][7])
            )
            continue
        if path == "collector.clock":
            dev = collections.defaultdict(list)
            for x in r:
                if x[2] == "sample" and x[3].startswith("WTG_SIM"):
                    dev[x[3]].append(int(x[5]))
            print(
                "sample_count/max_gap_ms",
                [
                    (k, len(v), max((y - x) / 1e6 for x, y in zip(v, v[1:])))
                    for k, v in sorted(dev.items())
                ],
            )
        else:
            for key in ["_on_message", "write_batch"]:
                z = [int(x[0]) for x in r if x[2] == key and x[3] == "end"]
                print(key, len(z), max(((y - x) / 1e6, x, y) for x, y in zip(z, z[1:])))
            print(
                "loop_max_ns",
                max((int(x[3]) for x in r if x[2] == "loop"), default=0),
                "gc2",
                [(x[0], x[3]) for x in r if x[2] == "gc" and x[4] == "2"],
            )
