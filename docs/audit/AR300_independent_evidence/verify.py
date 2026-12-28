"""仅校验证据自洽，不将故障场或未执行项改判。"""

from pathlib import Path
from collections import Counter, defaultdict
from hashlib import sha256
import csv, subprocess, sys

p = Path(__file__).parent.resolve()


def read(name):
    return list(csv.reader((p / name).open(), delimiter="\t"))


manifest = p / "SHA256SUMS"
if manifest.is_file():
    files = set()
    for line in manifest.read_text().splitlines():
        h, f = line.split("  ", 1)
        assert f not in files and (p / f).resolve().is_relative_to(p)
        assert sha256((p / f).read_bytes()).hexdigest() == h, f
        files.add(f)
    assert files == {
        str(f.relative_to(p))
        for f in p.rglob("*")
        if f.is_file() and f != manifest and "__pycache__" not in f.parts
    }
    print("SHA256", len(files))
by = defaultdict(list)
for suite, node, status, t in read("attempts.tsv"):
    by[node].append(status)
assert read("nodes.tsv") == [
    [k, v[0], v[-1], str(len(v)), str(v.count("FAIL")), str(v.count("BLOCKED"))]
    for k, v in sorted(by.items())
]
print(
    "attempts",
    Counter(s for v in by.values() for s in v),
    "nodes",
    Counter(v[-1] for v in by.values()),
)
assert len(list(p.glob("*/dispatch.tsv"))) == 13
for name in ["check", "summarize"]:
    assert (
        subprocess.check_output([sys.executable, "-B", p / (name + ".py")])
        == (p / (name + ".txt")).read_bytes()
    )
print("verified")
