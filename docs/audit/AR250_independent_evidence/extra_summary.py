"""补测独立读取故障前采集相位，逐段核验 JetStream、Kafka 和 TDengine。"""

import csv, sys, json, gzip, collections
from pathlib import Path
from datetime import datetime


def micros(t):
    a = datetime.fromisoformat(t)
    return int(a.timestamp()) * 1000000 + a.microsecond


root, out = map(Path, sys.argv[1:])
for name in ("inside", "cold"):
    d = root / name / "B"
    base = d if name != "cold" else root / "inside" / "B"
    if name == "cold":
        d = root / "inside" / "cold"
    dest = out / name
    dest.mkdir(exist_ok=True)
    start = int((base / "BEGIN").read_text()) // 1000
    end = start + 600000000
    grab = d / ("reread" if name != "seven" else "grab")
    js = {}
    sources = {}
    qual = collections.Counter()
    devices = collections.Counter()
    k = {}
    duplicates = collections.Counter()
    for line in grab.open():
        t = line.split()
        if t[0] == "J":
            js[t[1]] = t[2]
        elif t[0] == "P":
            key = js[t[1]]
            at = micros(t[3])
            if not start <= at < end:
                continue
            if key in sources:
                duplicates["source"] += 1
            sources[key] = (t[2], at)
            devices[t[2]] += 1
            if set(t[6]) != {"g"}:
                qual[t[2]] += 1
        elif t[0] == "K" and start <= micros(t[8]) < end:
            key = (t[7], t[1], t[6])
            if key in k:
                duplicates["kafka"] += 1
            k[key] = (t[10], t[4], t[1], t[2], t[3])
    data = {
        "elapsed_ns": int((base / "END").read_text())
        - int((base / "BEGIN").read_text()),
        "devices": devices,
        "bad": qual,
        "duplicates": duplicates,
        "outlets": collections.Counter(t + "_" + l for b, t, l in k),
    }
    modes = collections.Counter()
    seq = []
    for line in (d / "restart.t").open():
        if '"em_timing"' not in line:
            continue
        r = json.loads(line)
        if r["signal_id"] == "target" and start <= int(r["source_ns"]) // 1000 < end:
            v = json.loads(r["value"]["value_text"])
            modes[v.get("mode")] += 1
            seq.append(
                [
                    r["source_ns"],
                    v.get("mode"),
                    v.get("channel"),
                    v.get("target"),
                    v.get("output"),
                ]
            )
    data["modes"] = modes
    with gzip.open(dest / "modes.tsv.gz", "wt") as f:
        csv.writer(f, delimiter="\t").writerows(seq)
    meta = {}
    td = collections.Counter()
    for line in (d / "restart.history").open():
        kind, *r = line.split()
        if kind == "metadata":
            meta[r[0]] = tuple(r[1:])
        if kind == "td" and start <= int(r[2]) < end:
            td[r[0], r[1], int(r[2])] += 1
    data["conflict_or_missing"] = sum(
        meta.get(v[0]) != v[1:]
        for (_, topic, _), v in k.items()
        if topic == "windhub-history"
    )
    data["td_count"] = sum(td.values())
    data["absent_origin"] = sum(b not in sources for b, t, l in k)
    levels = sorted({l for b, t, l in k if t == "windhub-history"})
    data["missing"] = {}
    bykey = collections.Counter(sources.values())
    for l in levels:
        data["missing"][l] = [
            sum((b, "windhub-history", l) not in k for b in sources),
            sum(td[dev, l, t] != 1 for dev, t in sources.values()),
        ]
    if name != "seven":
        first = {dev: min(t for device, t in bykey if device == dev) for dev in devices}
        data["phase_us"] = first
        data["phase_errors"] = sum((t - first[dev]) % 100000 != 0 for dev, t in bykey)
        data["outages"] = []
        lines = (d.parent / "outages").read_text().splitlines()
        for x, y in zip(lines[::2], lines[1::2], strict=True):
            service, n, t = x.split()
            lo, hi = int(t) // 1000, int(y.split()[1]) // 1000
            assert max(first.values()) < lo
            keys = [
                (dev, t)
                for dev, anchor in first.items()
                for t in range(anchor, end, 100000)
                if lo <= t < hi
            ]
            data["outages"].append(
                [
                    service,
                    n,
                    lo,
                    hi,
                    len(keys),
                    sum(bykey[key] == 1 for key in keys),
                    *[sum(td[dev, l, t] == 1 for dev, t in keys) for l in levels],
                ]
            )
        measured = {}
        for line in (d / "points").open():
            t = line.split()
            if t[0] == "names":
                pts = [x[2:-17] for x in t[4 : t.index("quality")]]
            if t[0] == "values" and t[2] == "business" and start <= int(t[3]) < end:
                measured[t[1], int(t[3])] = dict(
                    zip(pts, json.loads(line.split(" ", 4)[4]))
                )
        match = collections.Counter()
        with gzip.open(dest / "points.tsv.gz", "wt") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            for line in grab.open():
                if not line.startswith("I "):
                    continue
                _, seq, dev, point = line.split(" ", 3)
                a = json.loads(point)
                t = micros(a["sample_time"])
                if not start <= t < end:
                    continue
                p = a["point_id"]
                val = measured.get((dev, t), {}).get(p)
                verdict = (
                    "exact"
                    if val == a["value"] and a["quality"] == "good"
                    else "invalid"
                    if a["quality"] != "good"
                    else "mismatch"
                )
                match[verdict] += 1
                w.writerow([seq, dev, t, p, a["value"], a["quality"], val, verdict])
        data["value_check"] = match
    (dest / "summary.json").write_text(json.dumps(data, indent=2))
    print(name, devices, data["missing"], modes, data.get("value_check"))
