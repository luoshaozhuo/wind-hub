"""Preserve sequence, device, measurement and completion times, quality, and independent readbacks."""

import gzip, os, json
from pathlib import Path

root = Path(__file__).parent / "stationa"
ids = {}
with (
    open(Path(os.environ["D"]) / "grab") as r,
    gzip.open(root / "samples.gz", "wt") as f,
    gzip.open(root / "readbacks.gz", "wt") as out,
):
    for l in r:
        if l.startswith("P "):
            _, n, dev, t, u, keys, q, *_ = l.split()
            print(n, dev, t, u, q, sep="\t", file=f)
            if dev.startswith("WTG_SIM"):
                ids[n] = [
                    (i, k)
                    for i, k in enumerate(keys.split(","))
                    if k.startswith("readback_")
                    or k in ("sim_active_power__wtg_sim", "sim_reactive_power__wtg_sim")
                ]
        elif l.startswith("A "):
            _, n, v = l.split(" ", 2)
            values = json.loads(v)
            print(
                n,
                json.dumps({k: [i, values[i]] for i, k in ids[n]}, separators=(",", ":")),
                sep="\t",
                file=out,
            )
