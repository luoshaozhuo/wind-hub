"""按 G1 原帧、转发事件和同请求受理核对设备、地址、时序、量纲及相邻重复写。"""

import collections
import csv
import gzip
import io
import math
import struct
from datetime import datetime
from pathlib import Path

from audit_lines import lines

p = Path(__file__).parent / "stationa"


def ns(x):
    return round(datetime.fromisoformat(x).timestamp() * 1e6) * 1000


def axis(x):
    return "Q" if "reactive" in x else "P" if "active" in x else "M" if "mode" in x else "I"


ports = {"a253": "Q", "a255": "P", "a257": "I", "a25d": "M"}
flow = collections.defaultdict(dict)
state = collections.Counter()
for line in lines(p / "forward.gz"):
    t, i, d, x, k, n, a = line.split()
    flow[i][k] = int(t)
    state[k] += 1
    if a != "-":
        flow[i]["capture"] = ns(a)
print("events", state)
requests = {}
pairs = collections.defaultdict(list)
for line in lines(p / "g1.gz"):
    t, s, d, seq, h = line.split()
    if len(h) == 34 and h[14:16] == "10":
        key = d, s, h[:4]
        assert key not in requests
        requests[key] = int(t), h
    elif h[14:16] in ("10", "90"):
        first, req = requests.pop((s, d, h[:4]))
        if h[14:16] == "10":
            assert req[12:24] == h[12:24]
        dev = f"WTG_SIM{int(s)-15020:02}"
        ax = ports[req[16:20]]
        val = struct.unpack(">i" if ax == "M" else ">f", bytes.fromhex(req[26:]))[0]
        pairs[dev, ax].append((first, int(t), val if ax == "M" else val * 1000, h[14:16]))
stats = collections.defaultdict(collections.Counter)
delays = collections.defaultdict(list)
used = set()
previous = {}
with io.StringIO() as out:
    for r in sorted(csv.reader(lines(p / "commands.tsv.gz"), delimiter="\t"), key=lambda r: r[6]):
        phase, rid, cid, dev, pt, val, a, b, *_ = r
        ax = axis(pt)
        m = flow[rid]
        z = stats[ax]
        k = dev, ax
        before = previous.get(k)
        previous[k] = r
        if phase != "main":
            continue
        z["commands"] += 1
        if "capture" not in m:
            z["no_capture"] += 1
            continue
        hits = [
            x for x in pairs[k] if x[0] - 1000 <= m["capture"] <= x[1] + 1000 and x[2] == float(val)
        ]
        if len(hits) != 1:
            z["nonunique"] += 1
            continue
        w, u, _, code = hits[0]
        assert (k, w) not in used
        used.add((k, w))
        z[code] += 1
        for key, dt in [
            ("queue", m["VALIDATING"] - m["QUEUED"]),
            ("g1_rpc", m["rpc"] - w),
            ("accept", ns(a) - w),
            ("g1_reply", u - w),
        ]:
            delays[ax, key].append(dt / 1e6)
        delta = w - flow[before[1]].get("wire", w) if before else 0
        m["wire"] = w
        if 0 < delta < 100000000:
            z["lt100"] += 1
            z["same"] += float(before[5]) == float(val)
            z["same_step"] += before[11] == r[11]
        print(
            cid,
            rid,
            dev,
            ax,
            w,
            u,
            m["capture"],
            m["QUEUED"],
            m["VALIDATING"],
            m["rpc"],
            ns(a),
            m.get("ACCEPTED"),
            delta,
            r[10],
            r[11],
            file=out,
        )
    assert out.getvalue() == gzip.decompress((p / "g1_links.gz").read_bytes()).decode()
print("unanswered", len(requests))
for k, v in stats.items():
    print(k, v, len([x for (dev, ax), a in pairs.items() if ax == k for x in a]))
for k, v in delays.items():
    v.sort()
    print(*k, len(v), *[round(v[math.ceil(len(v) * q) - 1], 4) for q in (0.5, 0.95, 0.99, 1)])
