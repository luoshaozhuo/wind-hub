"""交叉复核已安装反馈缺口和该安装步是否有独立交付。"""

import collections
import gzip
import json
from pathlib import Path

from audit_lines import lines

root = Path(__file__).parent
for m in sorted(p.parent.name for p in root.glob("*/digests")):
    d = root / m
    r = json.loads((d / "rpc.json").read_text())
    cnt = collections.Counter()
    if (d / "outputs.gz").is_file():
        with gzip.open(d / "outputs.gz", "rt") as f:
            out = {s[0]: s[1:] for s in map(str.split, f)}
        for line in lines(d / "exceptions.jsonl.gz"):
            x = json.loads(line)
            c = x["command"]
            v = out[c[2]]
            if c[10] != "APPLIED":
                continue
            cnt["miss"] += 1
            if v[1] == "0":
                cnt["no_batch"] += 1
            elif v[5] == "0":
                cnt["no_version"] += 1
            if not x["within"]:
                cnt["empty"] += 1
            elif v[5] != "0" and max(s[0] for s in x["within"]) * 1000 < int(v[5]):
                cnt["before_commit"] += 1
        cnt["version"] = sum(v[5] != "0" for v in out.values())
        cnt["encoded"] = sum(v[8] != "0" for v in out.values())
        cnt["no_batch_total"] = sum(v[1] == "0" for v in out.values())
    print(
        m,
        r["rpc"],
        r["peak"],
        r["per_gateway_max"],
        r["overlap"],
        r["unfinished"],
        r["archives"],
        r["archived"],
        dict(cnt),
    )
