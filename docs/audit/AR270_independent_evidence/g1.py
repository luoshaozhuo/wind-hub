"""只按请求、命令、设备和版本等值连接，保留发送和应答时间。"""

import csv, json, gzip, sys, collections, ast
from pathlib import Path

d, out = map(Path, sys.argv[1:])
rows = collections.defaultdict(dict)
for l in (d / "rpc.jsonl").open():
    if '"gateway_timing"' not in l and '"commander_timing"' not in l:
        continue
    r = json.loads(l)
    k = tuple(r.get(x) for x in ("request_id", "command_id", "device_id", "config_hash"))
    signal = r["signal_id"]
    if signal not in ("external_submit", "admission", "T24"):
        continue
    assert signal not in rows[k]
    rows[k][signal] = json.loads(r["value"]["value_text"])
events = {}
for l in (d / "all.log").open():
    if not l[0].isdigit():
        continue
    a = json.loads(ast.literal_eval(l.split(" ", 2)[2]))
    if a["event_type"] == "ACCEPTED":
        events[a["request_id"], a["command_id"], a["device_id"], a["config_reference"]] = a[
            "point_id"
        ]
c = collections.Counter()
with gzip.open(out / "g1.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for k, r in rows.items():
        ext = r.get("external_submit", {})
        t = r.get("T24", {})
        c[
            ext.get("source"), ext.get("accepted"), k in events, "admission" in r, t.get("state")
        ] += 1
        w.writerow(
            [
                *k,
                events.get(k),
                ext.get("T18"),
                ext.get("returned_ns"),
                r.get("admission", {}).get("T19"),
                t.get("T24"),
                t.get("state"),
            ]
        )
print(c, "unmatched", len(events.keys() - rows.keys()))
