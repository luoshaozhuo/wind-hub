"""按源码组与原始节点去重，保留每次尝试。"""

import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

d = Path(sys.argv[1])
o = Path(__file__).parent
rows = []


def add(group, node, status, t):
    code = "AR289"
    if group in ["fixgroup", "post", "patchedCheck"]:
        code = "EM-copy"
    elif group in ["patchedEcho", "patchedPhases", "patched104"]:
        code = "IEC-copy"
    elif group.startswith("patched"):
        code = "worktree"
    elif group.startswith("typed"):
        code = "typed"
    rows.append((code, group, node, status, str(t)))


for p in sorted(d.glob("*.xml"), key=lambda p: p.stat().st_mtime):
    for t in ET.parse(p).iter("testcase"):
        c = t.get("classname").split(".")
        i = next((i for i, n in enumerate(c) if n.startswith("test_")), len(c) - 1)
        node = "::".join(["/".join(c[: i + 1]) + ".py", *c[i + 1 :], t.get("name")])
        if t.get("name").startswith("test_terminal_phase"):
            node = "phase.py::" + t.get("name")
        if p.stem == "ui":
            node = "src/web_admin/" + t.get("classname") + "::" + t.get("name")
        if "test_command_echo" in node:
            node = "tests/core/protocol/iec104/test_command_echo.py::" + t.get("name")
        if "test_stop_poll" in node:
            node = "tests/energy_manager/test_stop_poll.py::" + t.get("name")
        add(
            p.stem,
            node,
            "FAIL"
            if any(t.find(x) is not None for x in ["failure", "error"])
            else "SKIP"
            if t.find("skipped") is not None
            else "PASS",
            t.get("time"),
        )
for name in [
    "iec104",
    "ctrl07",
    "ctrl08",
    "modbus",
    "ads",
    "patched104",
    "pre",
    "post",
    "webreal",
]:
    p = d / (name + ".log")
    if not p.exists() or not (d / (name + ".rc")).exists():
        continue
    s = p.read_text()
    if name in ["pre", "post"]:
        node = (
            "tests/energy_manager/test_stop_poll.py::"
            "test_stop_publishes_pending_query_exactly_once[True]"
        )
    elif name == "webreal":
        node = "Playwright::real_backend"
    else:
        node = (d / (name + ".allow")).read_text().strip()
    result = re.search(r"(\d+) (passed|failed|error|skipped).*?(\d+\.\d+)s", s)
    add(
        name,
        node,
        "PASS"
        if result and result[2] == "passed" and (d / (name + ".rc")).read_text().strip() == "0"
        else "FAIL",
        result[3] if result else "-",
    )


def write(name, items):
    with (o / (name + ".tsv")).open("w") as f:
        for r in items:
            print(*r, sep="\t", file=f)


rows.sort(key=lambda x: (d / (x[1] + ".log")).stat().st_mtime)
write("attempts", rows)
nodes = defaultdict(list)
for c, _g, n, s, _t in rows:
    nodes[c, n].append(s)
write(
    "nodes",
    [(c, n, v[0], v[-1], len(v), v.count("FAIL")) for (c, n), v in sorted(nodes.items())],
)
print(
    len(rows),
    Counter((c, v[0], v[-1]) for (c, n), v in nodes.items()),
    len({n for c, n in nodes}),
)
write(
    "runs",
    [
        (
            p.stem,
            p.read_text().strip(),
            hashlib.sha256(p.with_suffix(".log").read_bytes()).hexdigest(),
        )
        for p in sorted(d.glob("*.rc"))
        if p.with_suffix(".log").exists()
    ],
)
