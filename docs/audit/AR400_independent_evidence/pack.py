"""仅从私有证据目录生成可发布的复算输入。保留原序号、位精度、时间和质量。"""

import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from audit_lines import lines

root = Path(__file__).parent
w = Path(os.environ["W"])


def sha(f):
    with open(f, "rb") as r:
        return hashlib.file_digest(r, "sha256").hexdigest()


def pack(m):
    d = w / m
    p = w / "pub" / m
    o = root / m
    o.mkdir(exist_ok=True)
    for n in ("BEGIN", "END", "PREFIX", "clock", "images", "resource", "endstate"):
        if (d / n).is_file():
            shutil.copyfile(d / n, o / n)
    src = sha(w / "src.sha")
    files = list(d.glob("*.sha"))
    assert len(files) == 9 and all(sha(f) == src for f in files)
    (o / "checked").write_text("".join(f"{src}  {f.stem}\n" for f in sorted(files)))
    with open(o / "rpc.json", "w") as dst:
        subprocess.run([sys.executable, root / "rpc.py", d], stdout=dst, check=True)
    if m != "stationa":
        (o / "roles").write_text(
            "".join(" ".join(line.split()[:2]) + "\n" for line in lines(d / "owners"))
        )
        for n in ("internal.tsv.gz", "age.json", "result.json", "internal.txt"):
            if (p / n).is_file():
                shutil.copyfile(p / n, o / n)
    if m.startswith("reentry"):
        (o / "boundary").write_text(
            "".join(x for x in lines(d / "boundary.log") if x.startswith("receipt "))
            + "".join(x for x in lines(d / "em390") if "WTG_SIM10" in x)
        )
    for n in ("commands.tsv", "fc16.tsv", "exceptions.jsonl"):
        with open(p / n) as r, gzip.open(o / (n + ".gz"), "wt", compresslevel=4) as out:
            if n == "fc16.tsv":
                aliases = {}
                for line in r:
                    a = line.split()
                    ip = a[1]
                    a[1] = "".join(
                        f"{aliases.setdefault(x, len(aliases) + 1):08x}" for x in (ip[:8], ip[8:])
                    )
                    print(*a, sep="\t", file=out)
            else:
                shutil.copyfileobj(r, out)
    with open(d / "grab") as src, gzip.open(o / "grab.gz", "wt", compresslevel=4) as f:
        last = None
        for line in src:
            if line.startswith("P "):
                _, i, dev, t, u, ids, q, *rest = line.split()
                if not dev.startswith("WTG_SIM"):
                    continue
                assert rest == ["1", "0"]
                ix = [j for j, k in enumerate(ids.split(",")) if k.startswith("readback_")]
                assert ix and last is None
                last = i
                print(
                    "P",
                    i,
                    dev,
                    t,
                    u,
                    ",".join(ids.split(",")[j] for j in ix),
                    "".join(q[j] for j in ix),
                    file=f,
                )
            if line.startswith("A "):
                _, i, x = line.split(" ", 2)
                assert last == i
                last = None
                v = json.loads(x)
                print("A", i, json.dumps([v[j] for j in ix], separators=(",", ":")), file=f)
        assert last is None
    with open(o / "digests", "w") as out:
        for n in (
            "strict.tsv.gz",
            "plan.tsv.gz",
            "chain.tsv.gz",
            "versions.tsv.gz",
            "inputs.tsv.gz",
        ):
            if (p / n).exists():
                with gzip.open(p / n) as f:
                    print(hashlib.file_digest(f, "sha256").hexdigest(), n, file=out)
    with gzip.open(o / "timeline.gz", "wt", compresslevel=4) as out:
        for line in lines(p / "chain.tsv.gz"):
            x = line.split()
            print(x[0], *x[5:10], sep="\t", file=out)
    if (p / "versions.tsv.gz").exists():
        with gzip.open(o / "outputs.gz", "wt", compresslevel=4) as out:
            for line in lines(p / "versions.tsv.gz"):
                x = line.split()
                print(x[0], *x[3:12], sep="\t", file=out)
    for n in (
        "commander.schedule",
        "energy-manager.schedule",
        "sink.schedule",
        "commander.gc",
        "energy-manager.gc",
    ):
        if (d / n).exists():
            with gzip.open(o / (n + ".gz"), "wb", compresslevel=2) as out, open(d / n, "rb") as r:
                shutil.copyfileobj(r, out)
    print(m, flush=True)


for m in sys.argv[1:]:
    pack(m)
