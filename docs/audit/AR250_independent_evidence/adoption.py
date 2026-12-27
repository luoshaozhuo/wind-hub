"""逐秒关联调度输入、采用值、分配和三台机组状态。"""

import csv, sys, gzip
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

d, out = map(Path, sys.argv[1:])
start = int((d / "BEGIN").read_text())


def table(name):
    return dict((a[0], a[1:]) for a in csv.reader((d / name).open(), delimiter="|"))


qs = [table("q" + str(i)) for i in range(1, 4)]
stats = Counter()
with gzip.open(out / "adoption.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t")
    w.writerow(
        "offset_s grid_P grid_Q source_P source_Q adopted_P adopted_Q farm_P farm_Q send_P send_Q limit_P total_P total_Q".split()
        + [
            str(i) + "_" + k
            for i in range(1, 4)
            for k in "run mode q_control actual_P actual_Q theory_Q low_Q mid_Q set_Q monitor_Q feedback_Q feedback_P".split()
        ]
    )
    for stamp, r in table("farm").items():
        t = (
            datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc).timestamp()
            - start / 1e9
        )
        if not 0 <= t < 600:
            continue
        w.writerow(
            [round(t, 6), *r[:13], *[x for q in qs for x in q.get(stamp, [""] * 12)]]
        )
        stats[tuple(r[j] for j in [0, 2, 4, 8])] += 1
print(stats.most_common(16))
