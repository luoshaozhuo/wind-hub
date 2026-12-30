"""离线运行原严格脚本并比较全行摘要。所有临时展开文件在临时目录中。"""

import csv
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from audit_lines import lines

root = Path(__file__).resolve().parent


def check(m):
    d = root / m
    with tempfile.TemporaryDirectory(prefix="ar400_") as temp:
        base = Path(temp)
        o = base / m
        o.mkdir()
        for n in ("wirebig.py", "strict.py", "axisextra.py", "axis360.py"):
            shutil.copyfile(root.parent / "AR390_independent_evidence" / n, base / n)
        for n in ("BEGIN", "END", "internal.tsv.gz"):
            if (d / n).is_file():
                shutil.copyfile(d / n, o / n)
        for n in ("commands.tsv", "grab", "fc16.tsv"):
            with (
                gzip.open(d / (n + ".gz")) as src,
                open(o / ("frames" if n == "fc16.tsv" else n), "wb") as out,
            ):
                shutil.copyfileobj(src, out)

        def run(script, arg):
            subprocess.run(
                [sys.executable, base / script, arg], check=True, stdout=subprocess.DEVNULL
            )

        run("wirebig.py", o / "frames")
        run("strict.py", o)
        if m != "stationa":
            run("axisextra.py" if m in ("longb", "capacity", "fault") else "axis360.py", o)
            assert json.loads((o / "result.json").read_text()) == json.loads(
                (d / "result.json").read_text()
            )
        for line in (d / "digests").read_text().splitlines():
            sha, name = line.split()
            if name == "strict.tsv.gz" or name == "plan.tsv.gz" and m != "stationa":
                with gzip.open(o / name) as stream:
                    assert hashlib.file_digest(stream, "sha256").hexdigest() == sha, (m, name)
        if m == "stationa":
            with gzip.open(o / "plan.tsv.gz", "wt") as f:
                for r in csv.reader(lines(o / "commands.tsv"), delimiter="\t"):
                    if r[0] == "main":
                        print(0, 0, "-", r[3], r[4], "expected", r[2], "-", sep="\t", file=f)
        actual = subprocess.check_output([sys.executable, root / "actual.py", d, o])
        if (d / "actual.log").exists():
            assert actual == (d / "actual.log").read_bytes()
        matrix = (
            subprocess.check_output([sys.executable, root / "matrix.py", base])
            .decode()
            .splitlines()[1:]
        )
        if (root / "matrix.tsv").exists():
            expected = (root / "matrix.tsv").read_text().splitlines()
            assert matrix and all(line in expected for line in matrix)
        print(m, "OK", *matrix, actual.decode().strip(), sep="\n", flush=True)


for m in sys.argv[1:] or sorted(p.parent.name for p in root.glob("*/digests")):
    check(m)
