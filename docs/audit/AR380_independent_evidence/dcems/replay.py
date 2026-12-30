"""Recompute counts from isolated simulation evidence."""

from pathlib import Path
import csv, gzip, collections, json, math, struct
from datetime import datetime

root = Path(__file__).parent


def ns(t):
    return round(datetime.fromisoformat(t).timestamp() * 1e6) * 1000


def rows(p):
    with gzip.open(p, "rt") if p.suffix == ".gz" else p.open() as f:
        yield from csv.reader(f, delimiter="\t")


def quant(v):
    v = sorted(v)
    return (
        [len(v)] + [round(v[math.ceil(len(v) * p) - 1], 4) for p in (0.5, 0.95, 0.99, 0.999, 1)]
        if v
        else [0]
    )


for name in ("fault", "stationa", "ctrl"):
    d = root / name
    if not (d / "commands.tsv").exists():
        continue
    a, b = [int((d / k).read_text()) for k in ("BEGIN", "END")]
    commands = list(rows(d / "commands.tsv"))
    paired = {x[0]: x for x in rows(d / "paired.tsv")}
    inputs = list(rows(d / "g1.tsv"))
    index = collections.defaultdict(list)
    for i, row in enumerate(inputs):
        index[int(row[2])].append((i, row))
    print(
        name,
        a,
        b,
        (b - a) / 1e9,
        "G1",
        collections.Counter(x[3] for x in inputs if a <= int(x[0]) < b),
    )
    print("network", json.loads((d / "network.json").read_text()))
    strict = {}
    if (d / "strict.tsv.gz").exists():
        strict = {x[1]: x[7] for x in rows(d / "strict.tsv.gz")}
    expiry = {x[0]: ns(x[4]) - 2000000000 for x in rows(d / "match.tsv") if x[4] != "None"}
    g1events = {}
    if (d / "g1.events").exists():
        for line in open(d / "g1.events"):
            t, src, ident, msg, err = json.loads(line)
            g1events[msg.split()[-1]] = (src, ns(t))
    seen = set()
    states = collections.Counter()
    lat = []
    gaps = []
    for (
        phase,
        rid,
        cid,
        dev,
        point,
        value,
        start,
        end,
        state,
        outcome,
        installed,
        step,
        generation,
    ) in commands:
        if phase != "main":
            continue
        axis = "Q" if "reactive" in point else "P" if "active" in point else point

        def requested(reg, raw):
            if reg == "a25d":
                return struct.unpack(">i", bytes.fromhex(raw))[0]
            return 1000 * struct.unpack(">f", bytes.fromhex(raw))[0]

        regs = {"P": "a255", "Q": "a253", "wtg_inertia_target": "a257", "wtg_inertia_mode": "a25d"}
        hits = [
            (i, int(t))
            for i, (t, src, port, reg, raw, reply) in index[15020 + int(dev[-2:])]
            if regs[axis] == reg
            and float(value) == requested(reg, raw)
            and int(t) <= expiry[cid] <= int(reply)
        ]
        event = g1events.get(rid)
        if event:
            assert event[0] == ("gateway:gw-g1-wtg" if dev == "WTG_SIM01" else "g1-" + dev)
        if len(hits) == 1:
            i, t = hits[0]
            assert i not in seen
            seen.add(i)
            if cid in paired:
                gaps.append((int(paired[cid][-1]) - t) / 1e6)
        states[
            axis, state, installed, len(hits), bool(event), cid in paired, strict.get(cid, "-")
        ] += 1
        if end:
            lat.append((ns(end) - ns(start)) / 1e6)
    print("axis terminal model G1_matches G1_event G2 strict", states)
    print("accept_terminal_ms", quant(lat), "G1_G2reply_ms", quant(gaps))
    if name == "stationa":
        for lo, hi in [(a, a + 300000000000), (a + 300000000000, b), (a, b)]:
            ages = []
            c = collections.Counter()
            times = []
            g = []
            for line in gzip.open(d / "redis.gz", "rt"):
                t, u, values = line.split(" ", 2)
                if not lo <= int(t) < hi:
                    continue
                times.append(int(t))
                for x in json.loads(values):
                    if not x:
                        c["NIL"] += 1
                        continue
                    age = (int(u) - ns(x[0])) / 1e6
                    ages.append(age)
                    c[x[2]] += 1
                    c["age_ge500"] += age >= 500
            print(
                "part",
                lo,
                hi,
                "commands",
                sum(lo <= ns(x[6]) < hi for x in commands),
                "redis",
                c,
                quant(ages),
                "gaps",
                quant([(y - x) / 1e6 for x, y in zip(times, times[1:])]),
            )
        c = collections.Counter()
        for r in rows(d / "rows.tsv.gz"):
            key = "main" if a <= int(r[2]) * 1000 < b else "outside"
            c[key, tuple(r[-4:])] += 1
        print("source Kafka hot cold", c)
        ok = collections.Counter()
        for seq, level, name, n, m, k, t, floor in rows(d / "reliable.tsv.gz"):
            ok[level, n == m == "1" and bool(k) and k <= t and int(floor) >= int(seq)] += 1
        print("ACK", ok)
