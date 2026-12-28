"""从原 DG 录像复算故障首相位对应的最近非补算步。仅作定时诊断，匹配值以正式节点为准。"""

import csv, gzip, json, sys
from datetime import datetime, timedelta
from pathlib import Path

r, out = map(Path, sys.argv[1:])
parse = datetime.fromisoformat
with (out / "phases.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(
        [
            "fault",
            "generation",
            "slot",
            "nearest_sequence",
            "produced",
            "source",
            "watts",
            "delta_ms",
        ]
    )
    for a in csv.DictReader((out / "faults.tsv").open(), delimiter="\t"):
        p = Path((r / "gates" / (a["run"] + ".paths")).read_text().splitlines()[-1])
        (file,) = p.rglob(a["generation"] + ".jsonl.gz")
        saved = []
        with gzip.open(file) as stream:
            for line in stream:
                x = json.loads(line)
                if x.get("execution_only"):
                    continue
                (item,) = [
                    z
                    for z in x["points"]
                    if z["device_id"] == "WTG_SIM01"
                    and z["point_id"] == "sim_active_power__wtg_sim"
                ]
                saved.append((parse(x["produced_at"]), x["sequence"], item))
        t = parse(a["anchor"])
        period = timedelta(milliseconds=100)
        while t < parse(a["start"]):
            t += period
        errs = []
        while t < parse(a["end"]):
            at, n, z = min(saved, key=lambda x: abs(t - x[0]))
            err = (t - at).total_seconds() * 1000
            w.writerow([a["fault"], a["generation"], t, n, at, z["source_time"], z["value"], err])
            errs.append(abs(err))
            t += period
        print(a["fault"], len(errs), max(errs), sum(v > 20 for v in errs))
