import csv
import gzip
import hashlib
import math
import os
import xml.etree.ElementTree as ET
from pathlib import Path

w = Path(os.environ["W"])
out = w / "out"
with (out / "tests.tsv").open("w") as f:
    for x in ["tests", "extra", "final", "focused", "focused2", "focused3"]:
        for t in ET.parse(w / (x + ".xml")).iter("testcase"):
            print(
                x,
                t.get("classname"),
                t.get("name"),
                "PASS" if len(t) == 0 else t[0].tag,
                sep="\t",
                file=f,
            )
with (out / "wire.tsv").open("w") as f:
    print(
        "fault",
        "pause",
        "last_fc16_ns",
        "last_fc16_delta_ms",
        "exceptions",
        "first_exception_delta_ms",
        sep="\t",
        file=f,
    )
    for m in sorted(w.glob("f*/fault")):
        d = m.parent
        a = int(m.read_text().splitlines()[1].split()[1])
        b = int(m.read_text().splitlines()[3].split()[1])
        writes = []
        errors = []
        for line in (d / "frames").open():
            r = line.split()
            if len(r) != 6:
                continue
            t = int(r[0])
            p = r[5]
            if t > b or p[4:8] != "0000":
                continue
            if p[14:16] == "10" and len(p) >= 34 and int(r[3]) in range(15321, 15411):
                writes.append(t)
            if t >= a and p[14:16] in ["83", "84"] and int(r[2]) in range(15321, 15411):
                errors.append(t)
        print(
            d.name,
            a,
            max(writes, default=0),
            (max(writes) - a) / 1e6 if writes else "-",
            len(errors),
            (min(errors) - a) / 1e6 if errors else "-",
            sep="\t",
            file=f,
        )
with (out / "origins.tsv").open("w") as f:
    for p in sorted(w.glob("*/owners")):
        d = p.parent
        sha = hashlib.sha256((w / "src.sha").read_bytes()).hexdigest()
        matches = sum(hashlib.sha256(x.read_bytes()).hexdigest() == sha for x in d.glob("*.sha"))
        print(
            d.name,
            matches,
            hashlib.sha256(next(d.glob("ar380*.db")).read_bytes()).hexdigest(),
            (d / "BEGIN").read_text().strip(),
            (d / "END").read_text().strip(),
            sep="\t",
            file=f,
        )
with (out / "longb/windows.tsv").open("w") as f:
    d = out / "longb"
    a = int((d / "BEGIN").read_text())
    rows = list(
        csv.reader(
            gzip.decompress((d / "collector.tsv.gz").read_bytes()).decode().splitlines(),
            delimiter="\t",
        )
    )
    for i in range(2):
        slab = [r for r in rows if a + i * 300000000000 <= int(r[1]) < a + (i + 1) * 300000000000]
        v = sorted((int(r[6]) - int(r[1])) / 1e6 for r in slab)
        print(
            i,
            len(slab),
            sum(int(r[5]) - int(r[1]) >= 100000000 for r in slab),
            *[v[math.ceil(q * len(v)) - 1] for q in (0.5, 0.95, 0.99, 0.999, 1)],
            sep="\t",
            file=f,
        )
