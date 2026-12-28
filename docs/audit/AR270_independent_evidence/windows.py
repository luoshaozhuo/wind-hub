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
