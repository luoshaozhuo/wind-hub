"""从发布的资源与管理回执重算边界、节流、晚到分母。"""

from pathlib import Path
import json, gzip, collections

root = Path(__file__).parent
for m in ("reentry1", "reentry2", "reentry3"):
    d = root / m
    ev = (d / "boundary").read_text().splitlines()
    for line in ev[:2]:
        x = json.loads(line.split(" ", 1)[1])
        i = x["slot"]
        due = x["due_ns"]
        times = [
            int(r[1])
            for r in map(str.split, ev[2:])
            if x["sent_ns"] <= int(r[1]) <= x["returned_ns"]
        ]
        row = next(
            r.split("\t")
            for r in gzip.open(d / "internal.tsv.gz", "rt")
            if int(r.split("\t")[3]) == i
        )
        claim = round(json.loads(row[6])[0][1]["claimed_monotonic"] * 1e9)
        assert (
            len(times) == 4 and x["sent_ns"] <= min(times) <= max(times) <= x["returned_ns"] < claim
        )
        print(
            m,
            i,
            *[round((t - due) / 1e6, 4) for t in [x["sent_ns"], *times, x["returned_ns"], claim]],
        )
d = root / "longb"
roles = dict(x.split() for x in open(d / "roles"))
samples = collections.defaultdict(list)
for l in open(d / "resource"):
    x = l.split()
    if x[0] == "@" and int(x[1]) > int((d / "END").read_text()):
        break
    if x[0] in roles:
        samples[roles[x[0]]].append([int(x[2]) * 4, int(x[-2]), int(x[-1])])
for k, s in sorted(samples.items()):
    print(
        k, len(s), s[0][0], s[-1][0], max(x[0] for x in s), s[-1][1] - s[0][1], s[-1][2] - s[0][2]
    )
for m in ("longb", "blocked3"):
    d = root / m
    counts = collections.Counter()
    for l in gzip.open(d / "late_detail.gz", "rt"):
        if l.startswith("limit "):
            _, cid, deadline, wire, dg, start, finish, status = l.split()
            assert int(wire) < int(deadline) <= int(start) <= int(finish) < int(dg)
            counts[status] += 1
            if m == "longb" and int(deadline) < int((d / "PREFIX").read_text()):
                counts["prefix_deadline", status] += 1
    print(m, counts)
