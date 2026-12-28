"""从隔离短场和旧只读时间片核实采集质量及事务时序。"""

import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

r = Path(sys.argv[1])
a, b = [int((r / k).read_text()) for k in ("BEGIN", "END")]
slots = Counter()
with (Path(__file__).parent / Path(sys.argv[1]).resolve().name / "quality.tsv").open("w") as out:
    for line in (r / "grab").open():
        if not line.startswith("P "):
            continue
        _, seq, dev, t, received, points, q, *rest = line.split()
        if (
            not dev.startswith("WTG_SIM")
            or not a <= int(datetime.fromisoformat(t).timestamp() * 1e9) < b
        ):
            continue
        slots[dev] += 1
        print(seq, dev, t, received, q, sep="\t", file=out)
print(slots)
if len(sys.argv) > 2:
    with (
        (Path(__file__).parent / Path(sys.argv[1]).resolve().name / "ar270.tsv").open("w") as out,
        open(sys.argv[2]) as stream,
    ):
        for line in stream:
            if not line.startswith("1798431636"):
                continue
            t, ip, src, dst, seq, data = line.split()
            if data[:4] == "3481" and {15321, 15402, 15403} & {int(src), int(dst)}:
                print(t, src, dst, data[:18], sep="\t", file=out)
