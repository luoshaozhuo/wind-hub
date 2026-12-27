"""按附加场次记录逐周期目标、物理输入和命令终态，内部触发参考值不代替滤波后采样。"""

import sys, ast, json, math, csv, gzip
from datetime import datetime
from pathlib import Path
from collections import Counter


def ns(t):
    d = datetime.fromisoformat(t)
    return int(d.timestamp()) * 10**9 + d.microsecond * 1000


root, out = map(Path, sys.argv[1:3])
for name in sys.argv[3:]:
    d = root / name / "B"
    start, end = [int((d / f).read_text()) for f in ("BEGIN", "END")]
    g = (d.parent / "B.new").read_text().split('"')[1]
    a = Counter()
    dev = Counter()
    cmd = {}
    modes = Counter()
    dest = out / name
    dest.mkdir(exist_ok=True)
    for line in (d / "all.log").open():
        if not line[0].isdigit():
            continue
        e = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
        cmd.setdefault(e["command_id"], {})[e["event_type"]] = e
    with gzip.open(dest / "terminal.tsv.gz", "wt") as f:
        w = csv.writer(f, delimiter="\t")
        for k, x in cmd.items():
            r = x["ACCEPTED"]
            if not start <= ns(r["occurred_at"]) < end:
                continue
            state = x.get("COMPLETED", {}).get("state", "UNRESOLVED")
            a[state] += 1
            dev[r["device_id"]] += 1
            w.writerow(
                [
                    k,
                    r["device_id"],
                    r["point_id"],
                    r["requested_value"],
                    state,
                    x.get("FEEDBACK", {}).get("feedback_state", "NONE"),
                ]
            )
    with gzip.open(dest / "targets.tsv.gz", "wt") as f:
        w = csv.writer(f, delimiter="\t")
        for line in (d / "restart.t").open():
            if '"em_timing"' not in line:
                continue
            r = json.loads(line)
            if r["signal_id"] == "target" and start <= int(r["source_ns"]) < end:
                v = json.loads(r["value"]["value_text"])
                modes[v["mode"]] += 1
                w.writerow(
                    [
                        r["source_ns"],
                        v["source_ns"],
                        v["mode"],
                        v["target"],
                        v["output"],
                    ]
                )
    hits = Counter()
    with gzip.open(dest / "grid.tsv.gz", "wt") as f:
        w = csv.writer(f, delimiter="\t")
        for line in (d / "recordings" / (g + ".jsonl")).open():
            r = json.loads(line)
            assert r["generation_id"] == g
            if not start <= ns(r["produced_at"]) < end:
                continue
            p = {
                x["point_id"]: x["value"]
                for x in r["points"]
                if x["device_id"] == "GRID_SIM01"
            }
            freq, roc, u = (
                p["grid_frequency_2"],
                p["frequency_rocof"],
                p["grid_voltage"],
            )
            delta = 50 - freq
            for mode, hit in [
                ("pfr", abs(delta) >= 0.1),
                ("inr", abs(roc) >= 0.1),
                ("pvr", abs(u - 690) >= 2),
            ]:
                hits[mode] += hit
            w.writerow(
                [
                    r["sequence"],
                    ns(r["produced_at"]),
                    freq,
                    roc,
                    u,
                    p["sim_active_power__grid_sim"],
                    p["sim_reactive_power__grid_sim"],
                    math.copysign(max(abs(delta) - 0.02, 0) * 1000, delta),
                    r.get("execution_only", False),
                ]
            )
    stats = dict(
        generation=g,
        elapsed_ns=end - start,
        modes=modes,
        raw_threshold_steps=hits,
        devices=dev,
        states=a,
    )
    print(name, stats)
    (dest / "trial.json").write_text(json.dumps(stats, indent=2))
