"""真实墙钟边界与 pytest 自报耗时。"""

from pathlib import Path
import re, sys, csv

r = Path(sys.argv[1])
out = r / "public"
with (out / "durations.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(["stage", "start_ns", "end_ns", "seconds", "reference"])
    for d in sorted(
        [
            r / "main/A",
            r / "main/B",
            *r.glob("trialten*/B"),
            *[r / k / "B" for k in ("inside", "pfr", "inr", "pvr")],
        ]
    ):
        a, b = [int((d / tag).read_text()) for tag in ["BEGIN", "END"]]
        w.writerow([str(d.relative_to(r)), a, b, (b - a) / 1e9, "business"])
    for log in sorted(
        [
            *r.glob("test-*.log"),
            *r.glob("targeted*.log"),
            *[
                r / (k + ".log")
                for k in ("red", "green", "regression", "fixred", "fixgreen", "fixfinal")
            ],
        ]
    ):
        for l in log.read_text().splitlines()[-3:]:
            m = re.search(r"in ([0-9.]+)s", l)
            if m:
                w.writerow([log.stem, "", "", m[1], "pytest"])
