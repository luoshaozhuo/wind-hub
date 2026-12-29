"""用原始时间标记检验调度长尾与限流、GC 的区间重叠。"""

import bisect
import math
from pathlib import Path

root = Path.home() / ".local/share/wind-hub/AR370.work"
print("run segment N p99_ms tail throttled_interval realtime_gc both max_ms")
for name in ["cold", "healthy"]:
    for ix in range(1, 7):
        d = root / (name + str(ix))
        b, e = [int((d / k).read_text()) for k in ("BEGIN", "END")]
        cpu = [list(map(int, x.split())) for x in (d / "cpu").read_text().splitlines()[1:]]
        intervals = [(a[0], z[0]) for a, z in zip(cpu, cpu[1:], strict=False) if z[5] > a[5]]
        groups = {"loop": [], "redis": []}
        gc = {}
        starts = {}
        with (d / "sink.clock").open() as log:
            for line in log:
                t, p, k, *x = line.split()
                t = int(t)
                if k == "gc":
                    if x[0] == "start":
                        starts[p] = t
                    elif p in starts:
                        gc.setdefault(p, []).append((starts[p], t))
                elif k == "write_batch":
                    if x[0] == "start":
                        at = t
                    elif b <= t < e:
                        groups["redis"].append((at, t, p))
                elif k == "loop" and b <= t < e:
                    groups["loop"].append((t - int(x[0]), t, p))

        def overlaps(windows, a, z):
            i = bisect.bisect_left(windows, (z,)) - 1
            return i >= 0 and windows[i][1] > a

        for segment, v in groups.items():
            times = sorted(z - a for a, z, p in v)
            cut = times[math.ceil(len(times) * 0.99) - 1]
            tail = [
                (overlaps(intervals, a, z), overlaps(gc[p], a, z)) for a, z, p in v if z - a >= cut
            ]
            print(
                d.name,
                segment,
                len(v),
                cut / 1e6,
                len(tail),
                sum(i for i, j in tail),
                sum(j for i, j in tail),
                sum(i and j for i, j in tail),
                times[-1] / 1e6,
            )
