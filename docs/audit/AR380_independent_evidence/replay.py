"""核对每场源样本和协议配对对应的严格反馈、内部槽与设备轴分母。"""

import csv
import gzip
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

root = Path(__file__).resolve().parent
audit = root.parent


def replay(work, name):
    d = work / name
    with tarfile.open(root / (name + ".tar.gz")) as f:
        f.extractall(work, filter="data")

    def read(k):
        with gzip.open(d / k, "rt") as f:
            return list(csv.reader(f, delimiter="\t"))

    def obj(k):
        return json.loads((d / k).read_text())

    old = read("strict.tsv.gz"), read("plan.tsv.gz"), obj("result.json")
    with gzip.open(d / "grab.gz") as src, (d / "grab").open("wb") as dst:
        shutil.copyfileobj(src, dst)
    for script in ["strict.py", "axis360.py"]:
        subprocess.run([sys.executable, work / script, d], check=True, stdout=subprocess.DEVNULL)
    assert old == (read("strict.tsv.gz"), read("plan.tsv.gz"), obj("result.json"))
    by = defaultdict(Counter)
    cmd = {r[2]: r for r in csv.reader((d / "commands.tsv").open(), delimiter="\t")}
    pairs = {r[0] for r in csv.reader((d / "paired.tsv").open(), delimiter="\t")}
    for _slot, _, _, dev, axis, state, cid, link in old[1]:
        a = by[dev, axis]
        a["plan"] += state != "extra"
        a[state] += 1
        if cid != "-":
            a["paired"] += cid in pairs
            a["success"] += cmd[cid][8] == "SUCCEEDED"
            a["installed"] += cmd[cid][10] == "APPLIED"
            a["linked"] += link == "linked"
            a["unmatched"] += link != "linked"
    for (dev, axis), a in sorted(by.items()):
        print(
            name,
            dev,
            axis,
            *[
                a[k]
                for k in "plan expected missing extra paired success installed "
                "linked unmatched".split()
            ],
            sep="\t",
        )


with tempfile.TemporaryDirectory() as tmp:
    w = Path(tmp)
    for n, s in [("350", "strict.py"), ("360", "axis360.py")]:
        shutil.copy(audit / f"AR{n}_independent_evidence" / s, w)
    print(
        "scene device axis plan expected missing extra paired success installed "
        "linked unmatched".replace(" ", "\t")
    )
    for file in sorted(root.glob("*.tar.gz")):
        replay(w, file.name.split(".")[0])
    d = w / "longb"
    d.mkdir()
    for file in ["commands.tsv", "paired.tsv"]:
        shutil.copy(root / "longb" / file, d)
    with gzip.open(root / "longb/grab.gz") as src, (d / "grab").open("wb") as dst:
        shutil.copyfileobj(src, dst)
    subprocess.run([sys.executable, w / "strict.py", d], check=True, stdout=subprocess.DEVNULL)
    assert gzip.decompress((d / "strict.tsv.gz").read_bytes()) == gzip.decompress(
        (root / "longb/strict.tsv.gz").read_bytes()
    )
