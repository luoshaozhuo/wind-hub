"""每分钟按真实采样时刻取最近的热表与 SQLite 提交记录，附相邻探针的最高耗时。"""

import gzip
import os
from pathlib import Path

from audit_lines import lines

w = Path(os.environ["W"])
m = "longb"
d = w / m
o = Path(__file__).parent / m
o.mkdir(exist_ok=True)
end = int((d / "END").read_text())
rows = []
for line in lines(d / "resource"):
    x = line.split()
    if x[0] == "@":
        if int(x[1]) > end:
            break
        r = [int(x[1]), *x[2:5]]
        rows.append(r)
    if x[0] == "dg":
        r.extend([int(x[3]) * 4, *x[-3:]])
    if x[0] == "COMMAND_AUDIT":
        r.append(x[2])
assert len(rows) == 91
it = iter(lines(d / "dg390"))
hot = archive = pending = gc = count = 0
with open(o / "minute.tsv", "w") as f, gzip.open(o / "archive.gz", "wt") as a:
    print(
        (
            "minute timestamp root_free_bytes second_free_bytes host_available_KiB "
            "dg_rss_KiB fd sqlite_bytes files audit_seq hot pending archive_rows commits "
            "max_store_us max_lookup_us gc_stop"
        ).replace(" ", "\t"),
        file=f,
    )
    line = next(it)
    for i, r in enumerate(rows):
        high = look = count = gc = 0
        while (t := int(line.split()[0])) <= r[0]:
            _, k, *x = line.split()
            if k == "hot":
                hot, pending = map(int, x[:2])
                print(line, end="", file=a)
            if k == "_store":
                print(line, end="", file=a)
                if x[0] == "start":
                    st = t
                else:
                    archive = int(x[2])
                    high = max(high, t - st)
                    count += 1
            if k == "_lookup":
                if x[0] == "start":
                    ls = t
                else:
                    look = max(look, t - ls)
            if k == "gc" and x[0] == "stop":
                gc += 1
            line = next(it)
        print(i, *r, hot, pending, archive, count, high // 1000, look // 1000, gc, sep="\t", file=f)
