"""从宿主读取本场 Collector cgroup v2 的累计配额与节流计数。"""

import time, sys
from pathlib import Path

pid = int(sys.argv[1])
root = Path("/sys/fs/cgroup") / Path(f"/proc/{pid}/cgroup").read_text().split("::")[
    -1
].strip().lstrip("/")
print((root / "cpu.max").read_text().strip(), flush=True)
while (root / "cpu.stat").exists():
    stats = dict(l.split() for l in (root / "cpu.stat").read_text().splitlines())
    print(
        time.time_ns(),
        time.monotonic_ns(),
        *[
            stats.get(k, "-")
            for k in ("usage_usec", "nr_periods", "nr_throttled", "throttled_usec")
        ],
        flush=True,
    )
    time.sleep(0.025)
