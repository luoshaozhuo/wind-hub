"""还原现场 FC04 报文。在 G2 网卡测量，不将往返解释成纯 G2 代码耗时。"""

import re
import sys
from datetime import datetime
from pathlib import Path

root = Path(sys.argv[1])
case = sys.argv[2]
out = Path(__file__).parent
slots = []
for line in (root / "collector.log").open():
    m = re.search(
        r"Collector slot device=(WTG_SIM\d+) time=(\S+) skipped=(\d+) "
        r"wake_ms=(\S+) read_ms=(\S+) admission_ms=(\S+) late=True",
        line,
    )
    if m:
        dev, time, *v = m.groups()
        if case == "previous" and "08:18:25.010" not in time:
            continue
        slots.append((dev, round(datetime.fromisoformat(time).timestamp() * 1e9), *v))
req = {}
with (out / (case + "-slots.tsv")).open("w") as f:
    for line in (root / "frames").open():
        if line.startswith("ready"):
            continue
        t, ip, src, dst, seq, msg = line.split()
        if msg[14:16] != "04":
            continue
        if len(msg) == 24:
            req[dst, src, msg[:4]] = (int(t), msg[16:])
        elif (src, dst, msg[:4]) in req:
            at, reg = req.pop((src, dst, msg[:4]))
            for dev, a, *v in slots:
                if (
                    int(src) == (15321 if dev.endswith("01") else 15400 + int(dev[-2:]))
                    and a <= at < a + 180000000
                ):
                    print(
                        dev,
                        a,
                        *v,
                        src,
                        dst,
                        msg[:4],
                        reg,
                        at,
                        int(t),
                        int(t) - at,
                        sep="\t",
                        file=f,
                    )
    print(case, len(slots))
