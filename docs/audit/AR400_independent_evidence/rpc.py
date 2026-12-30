import collections
import json
import sys
from pathlib import Path

from audit_lines import lines

d = Path(sys.argv[1])
active = collections.Counter()
peak = collections.Counter()
counts = collections.Counter()
mx = 0
starts = {}
dur = []
archive = []
at = 0
bad = []
endpoints = set()
hot = []
store = None
for line in lines(d / "dg390"):
    t, f, *x = line.split()
    t = int(t)
    if f == "rpc":
        ph, k, ep = x
        endpoints.add(ep)
        if ph == "start":
            active[k] += 1
            peak[k] = max(peak[k], active[k])
            counts[k] += 1
            starts[k] = t
            mx = max(mx, sum(active.values()))
            if active[k] > 1:
                bad.append((t, k))
        else:
            active[k] -= 1
            dur.append(t - starts[k])
    elif f == "hot":
        hot.append(int(x[0]))
    elif f == "_store":
        if x[0] == "start":
            store = t
        else:
            archive.append((t, int(x[2]), (t - store) / 1e6))
out = {
    "rpc": sum(counts.values()),
    "gateway": len(counts),
    "peak": mx,
    "per_gateway_max": max(peak.values()),
    "overlap": len(bad),
    "unfinished": sum(active.values()),
    "counts": counts,
    "endpoint": sorted(endpoints),
    "hot_max": max(hot, default=0),
    "archives": len(archive),
    "archived": archive[-1][1] if archive else 0,
    "write_max_ms": max([x[2] for x in archive], default=0),
}
print(json.dumps(out, sort_keys=True))
