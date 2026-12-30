"""以纳秒差保存原生调用先后和网关编号。首行是编号表，正号进入，负号返回。"""

import collections
import gzip
import json
import os
import sys
from pathlib import Path

from audit_lines import lines

root = Path(__file__).parent
for p in sorted(root.glob("*/rpc.json")):
    d = p.parent
    r = json.loads(p.read_text())
    g = sorted(r["counts"])
    a = collections.Counter()
    counts = collections.Counter()
    peak = wtg = local = 0
    if "--project" in sys.argv:
        enc = {k: i for i, k in enumerate(g, 1)}
        t = 0
        with gzip.open(d / "native.gz", "wt", compresslevel=2) as out:
            print(*g, file=out)
            for line in lines(Path(os.environ["W"]) / d.name / "dg390"):
                if " rpc " not in line:
                    continue
                x, _, phase, k, ep = line.split()
                assert [ep] == r["endpoint"]
                print(int(x) - t, enc[k] if phase == "start" else -enc[k], file=out)
                t = int(x)
    with gzip.open(d / "native.gz", "rt") as f:
        assert f.readline().split() == g
        t = n = h = 0
        for line in f:
            delta, y = map(int, line.split())
            t += delta
            k = g[abs(y) - 1]
            z = 1 if y > 0 else -1
            n += z
            a[k] += z
            assert a[k] >= 0
            counts[k] += y > 0
            local = max(local, a[k])
            peak = max(peak, n)
            if "wtg" in k.lower():
                h += z
                wtg = max(wtg, h)
    assert dict(counts) == r["counts"] and (peak, local, n) == (
        r["peak"],
        r["per_gateway_max"],
        r["unfinished"],
    )
    print(d.name, peak, wtg, local, n)
