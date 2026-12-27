"""以必要控制实例和序号对比停机前后 TDengine 与导出结果，逐行核对证据身份。"""

import sys, json, gzip, csv
from pathlib import Path

d, out = map(Path, sys.argv[1:])
summary = json.loads((out / "independent.json").read_text())["archive"]
ids = {v["restart.t"]["instance"]: v["produced"] for v in summary.values()}
rows = {}
for f in ["drain.t", "restart.t", "rpc.jsonl"]:
    for line in (d / f).open():
        r = json.loads(line)
        i = r["instance_id"]
        if i not in ids:
            continue
        key = i, int(r["seq"])
        assert 1 <= key[1] <= ids[i]
        seen = rows.setdefault(key, {})
        assert f not in seen
        seen[f] = r["evidence_id"]
with gzip.open(out / "archive-keys.tsv.gz", "wt") as stream:
    w = csv.writer(stream, delimiter="\t")
    for (i, j), v in sorted(rows.items()):
        w.writerow([i, j, v.get("restart.t"), len(v), len(set(v.values()))])
print(
    ids, len(rows), sum(len(x) != 3 or len(set(x.values())) != 1 for x in rows.values())
)
