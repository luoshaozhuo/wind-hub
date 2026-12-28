"""按采样时间复核三台风机 EE 输入、厂商采用与原始帧时间。"""

import csv, gzip, json, sys, struct
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime

root = Path(__file__).parent


def ts(t):
    return datetime.fromisoformat(t).timestamp()


for s in "AB":
    d = root / s
    start = json.loads((d / "summary.json").read_text())["start_ns"] // 10**9
    rows = defaultdict(dict)
    with gzip.open(d / "values.tsv.gz", "rt") as f:
        for key, dev, point, t, orig, val, q in csv.reader(f, delimiter="\t"):
            if point in (
                "wind_speed",
                "sim_active_power__wtg_sim",
                "sim_active_power_setpoint__wtg_sim",
                "sim_demand_feedback",
            ) and dev.startswith("WTG"):
                rows[dev, ts(t) - start][point] = (val, q)
    for off in [1, 85, 170, 250, 310, 380, 420]:
        w = [a for (_, t), a in rows.items() if off <= t < off + 106]
        print(
            s,
            off,
            len(w),
            Counter(len(a) for a in w),
            Counter(q for a in w for _, q in a.values()),
        )
        print({p: len({a[p][0] for a in w if p in a}) for p in w[0]})
d = root / "formal"
a = json.loads((d / "ctrl08-ingress.json").read_text())
packets = [json.loads(l) for l in (d / "stamp.jsonl").read_text().splitlines() if l]
steps = {i: v for i, t, v in json.loads((d / "ctrl08-steps.json").read_text())}
for p in packets:
    p["kw"] = struct.unpack(">f", bytes.fromhex(p["words"]))[0]
print(
    "pause",
    Counter(
        (p["transaction"], p["kw"])
        for p in packets
        if p["time"] < ts(a["resume_requested_at"])
    ),
)
print("model", Counter(steps.values()))
for receipt in a["receipts"]:
    k = receipt["request_id"]
    t = ts(a["ingress_times"][k])
    frame = min(packets, key=lambda p: abs(t - p["time"]))
    cmd = receipt["commands"][0]
    i = cmd["effective_step"]
    print(
        k,
        frame["connection"][1],
        frame["transaction"],
        round(1000 * (t - frame["time"]), 3),
        frame["kw"],
        i,
        steps[i],
    )
