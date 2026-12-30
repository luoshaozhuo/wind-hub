"""Extract only simulated write fields and network counters. No vendor HTTP payloads."""

import sys, collections, json
from pathlib import Path

src = Path(sys.argv[1])
out = Path(__file__).parent / sys.argv[2]
p = {}
c = collections.Counter()
for line in (src / "gateway-g1.cap").open():
    if line.startswith("ready"):
        continue
    t, ip, x, y, seq, data = line.split()
    if data[14:16] != "10":
        continue
    if len(data) not in (34, 24):
        c["other"] += 1
        continue
    key = (x, y, data[:4], data[16:20]) if len(data) == 34 else (y, x, data[:4], data[16:20])
    if len(data) == 34:
        if key in p:
            c["repeat"] += 1
            continue
        p[key] = [t, x, y, data[16:20], data[26:], 0]
    elif key in p:
        p[key][-1] = t
    else:
        c["unpaired"] += 1
with (out / "g1.tsv").open("w") as f:
    for r in p.values():
        print(*r, sep="\t", file=f)
for file in ["net", "net2"]:
    if not (src / file).exists():
        continue
    with (out / (file + ".tsv")).open("w") as f:
        for line in (src / file).open():
            if line.startswith("ready"):
                continue
            t, ip, x, y, flags, size = line.split()
            c[file + "_packets"] += 1
            if "6379" in (x, y):
                c["redis"] += 1
            if int(flags) & 2:
                c[file + "_syn_" + (y if int(flags) == 2 else x)] += 1
                print(t, x, y, flags, sep="\t", file=f)
    c[file + "_last_ns"] = int(t)
(out / "network.json").write_text(json.dumps(c, sort_keys=True) + "\n")
