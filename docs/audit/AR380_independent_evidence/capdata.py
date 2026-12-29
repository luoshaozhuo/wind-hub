import gzip
import os
import sqlite3
from pathlib import Path

w = Path(os.environ["W"])
d = w / "capacity"
c = sqlite3.connect((d / "cmd/events.db").as_uri() + "?mode=ro&immutable=1", uri=True)
with gzip.open(w / "out/capacity.tsv.gz", "wt") as f:
    for r in c.execute(
        "select request_id,command_id,device_id,point_id,state,at_ms,io_settled "
        "from command_events where event_kind='COMPLETED' order by at_ms,receive_seq"
    ):
        print(*r, sep="\t", file=f)
with gzip.open(w / "out/generation.tsv.gz", "wt") as f:
    results = {
        r[1]: r[3:]
        for line in (d / "all.log").read_text().splitlines()
        if (r := line.split())[0] == "ACTUAL"
    }
    calls = {}
    for line in (d / "data-generator.clock").read_text().splitlines():
        t, p, name, phase, *args = line.split()
        if name == "update_inputs":
            req = args[0]
            if phase == "start":
                calls[req] = [t]
            else:
                calls[req].append(t)
    for k, v in calls.items():
        print(k, v[0], v[1] if len(v) > 1 else "-", *results[k], sep="\t", file=f)
    print(len(calls), len(results))
