"""逐条核查 G2 登记。登记不等同安装或反馈。"""

from pathlib import Path
import csv, gzip, sqlite3, sys, collections

root, out = map(Path, sys.argv[1:3])
for p in sorted(out.glob("trial*/all.tsv.gz")):
    d = root / p.parent.name
    db = sqlite3.connect(f"file:{d}/B-gw/execution.sqlite3?mode=ro&immutable=1", uri=True)
    journal = {
        (g, k): (e, gen)
        for g, k, e, gen in db.execute(
            "select gateway,request,execution,generation from execution where caller='commander'"
        )
    }
    count = collections.Counter()
    with gzip.open(p, "rt") as f, gzip.open(p.parent / "g2.tsv.gz", "wt") as o:
        w = csv.writer(o, delimiter="\t", lineterminator="\n")
        for r in csv.reader(f, delimiter="\t"):
            e, gen = journal.get(
                ("gateway-sim:gw-wtg-sim01" if r[4] == "WTG_SIM01" else "g2-" + r[4], r[2]),
                ("", ""),
            )
            w.writerow([r[2], r[4], e, gen, r[10], r[11], gen == r[12] and bool(gen)])
            count[bool(e), r[10]] += 1
    print(p.parent.name, count)
