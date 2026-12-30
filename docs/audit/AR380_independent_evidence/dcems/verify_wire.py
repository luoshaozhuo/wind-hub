"""Verify the unique G2 request, reply, event and model state from projected observations."""

import csv, gzip, struct
from datetime import datetime
from pathlib import Path

d = Path(__file__).parent / "stationa"


def ns(t):
    return int(round(datetime.fromisoformat(t).timestamp() * 1e6)) * 1000


def rows(name):
    with open(d / name) as f:
        yield from csv.reader(f, delimiter="\t")


pairs = {x[0]: x for x in rows("paired.tsv")}
events = {}
for line in gzip.open(d / "pages.gz", "rt"):
    t, dev, pt, k, e = line.split()
    assert k not in events
    events[k] = (ns(t), "WTG_SIM01" if dev.startswith("gateway-sim:") else dev[3:], pt)
actual = {}
for line in gzip.open(d / "actual.gz", "rt"):
    _, k, dev, state, step, gen = line.split()
    assert k not in actual
    actual[k] = [state, step, gen]
frames = {}
for line in gzip.open(d / "gateway-g2.gz", "rt"):
    t, x, y, seq, data = line.split()
    if len(data) in (24, 34):
        assert t not in frames
        frames[t] = (x, y, data)
matches = {x[0]: x[2] for x in rows("match.tsv")}
assert len(matches) == 5730 and len(pairs) == len(events) == len(actual) == 5725
for row in rows("commands.tsv"):
    phase, rid, cid, dev, pt, val, start, end, state, outcome, *result = row
    if cid not in pairs:
        assert outcome == "NOT_SENT" and matches[cid] == "-"
        continue
    _, port, client, addr, tid, head, t, u = pairs.pop(cid)
    assert int(port) == (15321 if dev.endswith("01") else 15400 + int(dev[-2:]))
    reg = {"wtg_inertia_target": "0008", "wtg_inertia_mode": "000a"}.get(
        pt, "0005" if "reactive" in pt else "0001"
    )
    assert head == "0110" + reg + "0002"
    value = (
        struct.pack(">i", int(float(val)))
        if pt == "wtg_inertia_mode"
        else struct.pack(">f", float(val))
    )
    assert frames.pop(t) == (client, port, tid + "0000000b" + head + "04" + value.hex())
    assert frames.pop(u) == (port, client, tid + "00000006" + head)
    k = matches[cid]
    at, origin, axis = events.pop(k)
    assert (origin, axis) == (dev, pt) and ns(start) <= int(t) <= at <= int(u) <= ns(end)
    assert actual.pop(k) == result
assert not any([pairs, events, actual, frames])
print("5725 unique G2 pairs including 20 warmup, 5 NOT_SENT")
