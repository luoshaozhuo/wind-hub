"""半开槽逐一复算 DG 对相位的时间距离。不能由时距推定持久化值。"""

import json, gzip, csv, sys
from datetime import datetime, timedelta
from pathlib import Path

root, old, out = map(Path, sys.argv[1:])


def dt(v):
    return datetime.fromisoformat(v)


with (out / "phases.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow("round fault slot sequence delta_ms outside20".split())
    for r, name in [(root, "formal"), (old, "formal")]:
        d = (
            r
            / "rawtests"
            / Path((r / "gates" / (name + ".paths")).read_text().splitlines()[-1]).name
        )
        for p in d.rglob("full-chain-fault-*.json"):
            a = json.loads(p.read_text())
            b = a["source_durable_reconciliation"]
            t = dt(b["phase_anchor"])
            while t < dt(a["fault_start"]):
                t += timedelta(milliseconds=100)
            data = next(p.parents[2].rglob(a["generation_id"] + ".jsonl.gz"))
            rows = []
            for l in gzip.open(data, "rt"):
                x = json.loads(l)
                if x.get("execution_only"):
                    continue
                for pt in x["points"]:
                    if (
                        pt["device_id"] == "WTG_SIM01"
                        and pt["point_id"] == "sim_active_power__wtg_sim"
                    ):
                        rows.append((dt(pt["source_time"]), x["sequence"]))
            deltas = []
            while t < dt(a["fault_end"]):
                u, i = min(rows, key=lambda v: abs(v[0] - t))
                delta = (u - t).total_seconds() * 1000
                deltas.append(abs(delta))
                w.writerow(
                    [
                        ("AR260-" if r == root else "AR250-") + name,
                        a["fault"],
                        t,
                        i,
                        delta,
                        int(abs(delta) > 20),
                    ]
                )
                t += timedelta(milliseconds=100)
            print(
                name,
                a["fault"],
                len(deltas),
                sum(e > 20 for e in deltas),
                min(deltas),
                max(deltas),
            )
