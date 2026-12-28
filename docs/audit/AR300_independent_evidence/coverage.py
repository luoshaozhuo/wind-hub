from pathlib import Path

assert not Path("/capture/ee.db-wal").exists()
import sqlite3

db = sqlite3.connect("file:/capture/ee.db?mode=ro&immutable=1", uri=True)
for row in db.execute(
    "select target,first,last,status,events,samples,pending,reason,checked,revision from ee_coverage where task like 'tracking-%' order by target,first"
):
    print(*row, sep="\t")
