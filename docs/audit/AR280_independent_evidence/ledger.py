"""按运行结束顺序汇总 XML 和显式 pytest 日志，不从收集清单计数。"""

import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

r = Path(sys.argv[1])
out = Path(__file__).parent
ledger = defaultdict(list)


def xml(file):
    for t in ET.parse(file).iter("testcase"):
        path = t.get("classname").split(".")
        cls = ""
        if path[-1].startswith("Test"):
            cls = path.pop() + "::"
        yield (
            "/".join(path) + ".py::" + cls + t.get("name"),
            next(
                (s.upper() for s in ["failure", "error", "skipped"] if t.find(s) is not None),
                "PASSED",
            ).replace("FAILURE", "FAILED"),
            t.get("time"),
        )


with (out / "runs.tsv").open("w") as f, (out / "attempts.tsv").open("w") as g:
    for p in sorted(r.glob("*.rc"), key=lambda x: x.stat().st_mtime):
        name = p.stem
        log = p.with_suffix(".log")
        data = log.read_bytes() if log.exists() else b""
        text = data.decode(errors="replace")
        entries = []
        duration = "-"
        if name in (
            "fast",
            "emfast",
            "webfast",
            "protocol",
            "manual",
            "station",
            "sink-offline-exit",
        ):
            for file in (
                (r / "junit" / name)
                if (r / "junit" / name).exists()
                else Path(text.splitlines()[0])
            ).glob("*/result.xml"):
                entries.extend(xml(file))
        elif name in ("final", "bound"):
            entries = list(xml(r / (name + ".xml")))
        else:
            entries = [
                (k, s, "-")
                for k, s in re.findall(
                    r"^(tests/[^\n]+?\.py::[^\n]+?) (PASSED|FAILED|SKIPPED|ERROR)(?= |$)",
                    text,
                    re.M,
                )
            ]
        times = re.findall(r" in ([0-9.]+)s", text)
        if times:
            duration = times[-1]
        print(
            name,
            p.read_text().strip(),
            duration,
            len(entries),
            hashlib.sha256(data).hexdigest(),
            sep="\t",
            file=f,
        )
        for k, s, t in entries:
            print(name, k, s, t, sep="\t", file=g)
            ledger[k].append((name, s))
        if entries:
            print(name, len(entries), Counter(x[1] for x in entries))
with (out / "nodes.tsv").open("w") as f:
    for k, v in sorted(ledger.items()):
        print(k, *v[0], *v[-1], len(v), sep="\t", file=f)
print(
    "unique",
    len(ledger),
    "first",
    Counter(v[0][1] for v in ledger.values()),
    "latest",
    Counter(v[-1][1] for v in ledger.values()),
)
