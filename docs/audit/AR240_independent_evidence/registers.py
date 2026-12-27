"""逐步保留现场设定寄存器、生效目标、独立模型出力与闭锁状态。"""

import sys, json, gzip, csv
from pathlib import Path
from collections import Counter, defaultdict

d, out = map(Path, sys.argv[1:])
commands = defaultdict(list)
with gzip.open(out / "execution.tsv.gz", "rt") as f:
    for row in csv.reader(f, delimiter="\t"):
        commands[row[1], int(row[2]), row[6]].append(row)
n = Counter()
cols = "readback_active readback_reactive readback_inertia_mode readback_inertia_target readback_reactive_blocked sim_active_power_setpoint__wtg_sim sim_reactive_power_setpoint__wtg_sim sim_active_power__wtg_sim sim_reactive_power__wtg_sim sim_demand_feedback sim_q_feedback".split()
with gzip.open(out / "registers.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t")
    w.writerow(["generation", "step", "device", "commands", *cols])
    for g in json.loads((out / "independent.json").read_text())["window_generations"]:
        for line in (d / "recordings" / (g + ".jsonl")).open():
            r = json.loads(line)
            v = defaultdict(dict)
            for x in r["points"]:
                if x["device_id"].startswith("WTG"):
                    v[x["device_id"]][x["point_id"]] = x["value"]
            for dev, p in v.items():
                k = g, r["sequence"], dev
                rows = commands.pop(k, [])
                w.writerow([*k, ",".join(x[0] for x in rows), *[p[x] for x in cols]])
                for x in rows:
                    raw = p[
                        "readback_"
                        + {
                            "sim_reactive_power_setpoint__wtg_sim": "reactive",
                            "sim_active_power_setpoint__wtg_sim": "active",
                            "wtg_inertia_target": "inertia_target",
                            "wtg_inertia_mode": "inertia_mode",
                            "wtg_reactive_blocked": "reactive_blocked",
                        }[x[7]]
                    ]
                    n["raw_match" if raw == float(x[9]) else "raw_diff"] += 1
                    if float(x[10]) != float(x[9]):
                        n[
                            "inertia_override"
                            if p["readback_inertia_mode"]
                            and p["readback_inertia_target"] == float(x[10])
                            else "check"
                        ] += 1
assert not commands
print(d.name, n)
