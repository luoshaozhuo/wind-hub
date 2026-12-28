"""按节点、网关和精确请求去重。不同请求的成功不能结转。"""

import gzip, json
from collections import Counter, defaultdict
from pathlib import Path

root = Path(__file__).resolve().parent
for p in sorted(root.glob("g1-*.jsonl.gz")):
    grouped = defaultdict(lambda: defaultdict(set))
    with gzip.open(p, "rt") as f:
        for line in f:
            x = json.loads(line)
            if "request" not in x:
                continue
            group = grouped[x["node"].rsplit("::", 1)[1]]
            if "gateway" in x:
                group[x["gateway"], x["request"]].add(x["code"] or "WRITE")
            else:
                group["query", x["request"]].add(x.get("error", "RECEIPT"))
    for node, g in sorted(grouped.items()):
        stats = Counter(
            (gw, ",".join(sorted(s)), ",".join(sorted(g.get(("query", req), ()))))
            for (gw, req), s in g.items()
            if gw != "query"
        )
        print(p.name, node, sorted(stats.items()))
