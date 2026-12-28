"""仅按 EM 的 cycle_id 和 request_id 连接分配、送交及 Commander 接纳集合。"""

import sys, csv, json, gzip
from pathlib import Path
from collections import defaultdict, Counter

root, out = map(Path, sys.argv[1:3])
for name in sys.argv[3:]:
    d = root / name / "B"
    dest = out / name
    accepted = defaultdict(set)
    with gzip.open(dest / "all.tsv.gz", "rt") as f:
        for row in csv.reader(f, delimiter="\t"):
            if row[0] == "main":
                accepted[row[3]].add((row[4], "q" if "reactive" in row[5] else "p"))
    sub = defaultdict(dict)
    values = defaultdict(dict)
    with (d / "rpc.jsonl").open() as f:
        for l in f:
            if '"em_timing"' not in l:
                continue
            r = json.loads(l)
            sig = r.get("signal_id")
            if sig not in ("allocation", "submit"):
                continue
            data = json.loads(r["value"]["value_text"])
            if sig == "allocation":
                values[r["cycle_id"]][r["device_id"]] = data.get("set")
            else:
                sub[r["request_id"]][data["channel"]] = r["cycle_id"]
    stats = Counter()
    with gzip.open(dest / "allocation.tsv.gz", "wt") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        for k, a in accepted.items():
            for ch, cycle in sub[k].items():
                for i in range(1, 11):
                    dev = f"WTG_SIM{i:02d}"
                    val = values[cycle].get(dev, "ABSENT")
                    ok = (dev, ch) in a
                    stats[
                        ok, ("ABSENT" if val == "ABSENT" else "NULL" if val is None else "SET")
                    ] += 1
                    w.writerow([k, cycle, dev, ch, val, ok])
    print(name, stats, "missing_request", len(accepted.keys() - sub.keys()), flush=True)
