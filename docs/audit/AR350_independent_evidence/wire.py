"""按 TCP 端点、事务号、单元、寄存器、时序和二进制值交叉核对真实 Modbus 写。"""

import collections
import csv
import datetime
import struct
import sys
from pathlib import Path

root = Path(__file__).parent / Path(sys.argv[1]).resolve().parent.name
if len(sys.argv) > 1:
    raw = Path(sys.argv[1])
    with (root / "fc16.tsv").open("w") as out:
        for line in raw.open():
            if line.startswith("ready"):
                continue
            t, ip, src, dst, seq, msg = line.split()
            if msg[14:16] == "10" and len(msg) in (24, 34):
                print(t, ip, src, dst, seq, msg, sep="\t", file=out)


def rows(name):
    with (root / name).open() as f:
        yield from csv.reader(f, delimiter="\t")


pairs = collections.defaultdict(dict)
for t, ip, src, dst, _seq, msg in rows("fc16.tsv"):
    req = len(msg) == 34
    server, client, addr = (dst, src, ip) if req else (src, dst, ip[8:] + ip[:8])
    key = server, client, addr, msg[:4], msg[12:24]
    assert req not in pairs[key]
    pairs[key][req] = (int(t), msg[26:])
stats = collections.Counter()
with (root / "paired.tsv").open("w") as f:
    for r in rows("commands.tsv"):
        phase, rid, cid, dev, axis, val, start, end, state, outcome, model, step, g = r
        port = 15321 if dev.endswith("01") else 15400 + int(dev[-2:])
        reg = "0005" if "reactive" in axis else "0001"
        reg = {"wtg_inertia_target":"0008","wtg_inertia_mode":"000a"}.get(axis,reg)
        a, b = [round(datetime.datetime.fromisoformat(x).timestamp() * 1e9) for x in (start, end)]
        hits = [
            k
            for k, v in pairs.items()
            if int(k[0]) == port
            and k[4] == "0110" + reg + "0002"
            and True in v
            and False in v
            and a <= v[True][0] <= v[False][0] <= b
            and v[True][1] == (struct.pack(">i", int(val)) if axis=="wtg_inertia_mode" else struct.pack(">f", float(val))).hex()
        ]
        stats[phase, len(hits)] += 1
        if len(hits) == 1:
            k = hits[0]
            v = pairs.pop(k)
            print(cid, *k, v[True][0], v[False][0], sep="\t", file=f)
print(stats, "remaining", len(pairs))
