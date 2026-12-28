"""同时间同列双查询与 RPC 逐值比较，观察原生单精度位模式。"""

import json, struct, sys
from pathlib import Path

for p in sorted(Path(sys.argv[1]).glob("targeted*-*.json")):
    a = json.loads(p.read_text())
    print(p.name, a["sql"], a["secondary"], a["index"])
    x, y = a["options"]["start"], a["options"]["end"]

    def select(k):
        rows = [r for r in a[k] if x <= r["time"] < y]
        m = {r["time"]: r["value"] for r in rows}
        assert len(m) == len(rows)
        return m

    rpc = select("rpc")
    for k in ["observed", "alternate"]:
        m = select(k)
        keys = rpc.keys() & m.keys()
        print(
            k,
            len(rpc),
            len(m),
            len(keys),
            sum(rpc[t] == m[t] for t in keys),
            sum(struct.pack("!f", rpc[t]) == struct.pack("!f", m[t]) for t in keys),
        )
