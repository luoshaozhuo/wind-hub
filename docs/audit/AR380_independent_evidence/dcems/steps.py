"""Observed sequence only. Link to the first later active command for each turbine."""

from datetime import datetime
import csv, gzip, json
from pathlib import Path

d = Path(__file__).parent / "stationa"
a, b = [int((d / k).read_text()) for k in ("BEGIN", "END")]


def ns(t):
    return round(datetime.fromisoformat(t).timestamp() * 1e6) * 1000


def dt(t):
    return round((t - a) / 1e9, 4)


target = None
steps = []
for l in gzip.open(d / "agc.gz", "rt"):
    x = json.loads(l.split(" ", 3)[3])
    t = ns(x["sample_time"])
    if not a <= t < b:
        continue
    assert x["quality"] == "good"
    if target != x["value"]:
        target = x["value"]
        steps.append((t, target))
data = []
for l in gzip.open(d / "measurements.gz", "rt"):
    t, v = l.split(" ", 1)
    data.append((int(t), json.loads(v)))
times = {
    n: (dev, ns(t))
    for n, dev, t, u, q in csv.reader(gzip.open(d / "samples.gz", "rt"), delimiter="\t")
}
measure = []
for l in gzip.open(d / "readbacks.gz", "rt"):
    n, v = l.split(None, 1)
    dev, t = times[n]
    measure.append((t, dev, json.loads(v)["sim_active_power__wtg_sim"][1]))
cmd = sorted(
    (ns(r[6]), r[3], r[2], float(r[5]))
    for r in csv.reader(open(d / "commands.tsv"), delimiter="\t")
    if r[4].startswith("sim_active")
)
for (start, value), end in zip(steps, [x[0] for x in steps[1:]] + [b]):
    at = next(
        t
        for t, v in data
        if start <= t < end and float(v.get("fp_emsGridDispatchAct", -1)) == value
    )
    first = {}
    for t, dev, cid, z in cmd:
        if at < t < end:
            first.setdefault(dev, (cid, z, t))
    last = {dev: (t, v) for t, dev, v in sorted(measure) if end - 300000000 <= t < end}
    assert len(first) == len(last) == 10
    print(
        dt(start),
        value,
        dt(at),
        dt(max(x[2] for x in first.values())),
        round(sum(x[1] for x in first.values()) / 1000, 3),
        round(sum(x[1] for x in last.values()) / 1000, 3),
        ",".join(x[0] for x in first.values()),
        sep="\t",
    )
