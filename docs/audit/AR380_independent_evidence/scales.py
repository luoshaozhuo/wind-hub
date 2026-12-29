import os
import sqlite3
from pathlib import Path

from scripts.deployment.station_bundle import build

for n in (30, 100):
    p = Path(os.environ["W"]) / f"load{n}"
    try:
        build(p, count=n, simulate_remote=True)
    except Exception as e:
        print(n, type(e).__name__, str(e)[:100])
        continue
    for mode in ("em", "dcems"):
        c = sqlite3.connect(
            (p / "candidate" / mode / "configuration.sqlite3").as_uri() + "?mode=ro",
            uri=True,
        )
        print(
            n,
            mode,
            c.execute(
                "select protocol,count(*) from inst_device where enabled=1 "
                "and id like 'WTG_SIM%' group by 1"
            ).fetchall(),
            c.execute("select count(*) from pt_point where set_id='wtg_sim'").fetchone()[0],
            c.execute(
                "select max(n) from (select count(*) n from pt_point group by set_id)"
            ).fetchone()[0],
        )
