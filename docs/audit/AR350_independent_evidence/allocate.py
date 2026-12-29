"""只展开控制器已发布的分配和参与信息，最终写入另见命令表。"""

import collections
import json
import sys
from pathlib import Path

r = Path(sys.argv[1])
seen = set()
n = collections.Counter()
with (
    (r / "trace").open() as src,
    (Path(__file__).parent / Path(sys.argv[1]).resolve().name / "allocation.tsv").open("w") as out,
):
    for line in src:
        if not line.startswith("{"):
            continue
        v = json.loads(line)
        assert "gap" not in v
        a = v["data"].get("allocation")
        if not a:
            continue
        k = a["cycle_id"]
        assert k not in seen
        seen.add(k)
        ch = a["channel"][-1].lower()
        states = {s["device_id"]: s for s in a["device_states"]}
        if "allocations" not in a:
            print("EMPTY_ALLOCATION", k, ch, len(states))
        for z in a.get("allocations", []):
            d = z["device_id"]
            t = z.get(ch + ("_set_kw" if ch == "p" else "_set_kvar"))
            n[ch, z["reason"]] += 1
            print(
                v["sequence"],
                a["snapshot_at"],
                k,
                a["config_hash"],
                ch,
                d,
                states[d].get("participating_" + ch, False),
                z["reason"],
                t,
                sep="\t",
                file=out,
            )
print(n)
