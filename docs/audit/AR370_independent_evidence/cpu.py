import sys
import time
from pathlib import Path

p = Path("/proc") / sys.argv[1]
root = Path("/sys/fs/cgroup") / (p / "cgroup").read_text().split("::")[-1].strip().lstrip("/")
print((root / "cpu.max").read_text().strip(), flush=True)
try:
    while (p / "schedstat").exists():
        cpu = dict(entry.split() for entry in (root / "cpu.stat").read_text().splitlines())
        print(
            time.time_ns(),
            *[
                cpu[k]
                for k in (
                    "usage_usec user_usec system_usec " "nr_periods nr_throttled throttled_usec"
                ).split()
            ],
            flush=True,
        )
        time.sleep(0.05)
except (FileNotFoundError, ProcessLookupError):
    pass
