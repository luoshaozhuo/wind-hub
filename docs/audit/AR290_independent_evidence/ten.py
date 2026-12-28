"""按请求和命令身份连接回执与 DG 记录。"""

import ast
import collections
import csv
import datetime
import json
import sys
from pathlib import Path

r = Path(sys.argv[1])
dest = Path(__file__).parent / Path(sys.argv[1]).resolve().name
a, b = [int((r / k).read_text()) for k in ("BEGIN", "END")]
events = collections.defaultdict(dict)
dg = {}
requests = collections.defaultdict(list)
for line in (r / "all.log").open():
    if line.startswith("ACTUAL "):
        _, k, dev, s, i, g = line.split()
        dg[k] = (s, i, g)
    elif line[0].isdigit():
        e = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
        events[e["command_id"]][e["event_type"]] = e
with (dest / "commands.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for k, v in events.items():
        e = v["ACCEPTED"]
        z = v.get("COMPLETED", {})
        t = int(datetime.datetime.fromisoformat(e["occurred_at"]).timestamp() * 1e9)
        p = "main" if a <= t < b else "warmup" if t < a else "end"
        row = [
            p,
            e["request_id"],
            k,
            e["device_id"],
            e["point_id"],
            e["requested_value"],
            e["occurred_at"],
            z.get("occurred_at"),
            z.get("state"),
            z.get("outcome"),
            *dg.get(k, ("missing", "", "")),
        ]
        w.writerow(row)
        requests[p, e["request_id"]].append(row)
print(collections.Counter((p, len(q), len({r[3] for r in q})) for (p, _), q in requests.items()))
print(collections.Counter((r[0], *r[8:11]) for q in requests.values() for r in q))
