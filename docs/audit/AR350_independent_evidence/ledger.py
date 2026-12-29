"""保留每一次真实尝试，按节点标识合并首末结果。"""

from pathlib import Path
import sys, xml.etree.ElementTree as ET, re, hashlib
from collections import defaultdict, Counter

r = Path(sys.argv[1])
o = Path(__file__).parent
rows = []


def add(group, node, status, t):
    rows.append([group, node, status, t])


for path in r.glob("*.xml"):
    for item in ET.parse(path).iter("testcase"):
        name = item.get("name")
        cls = item.get("classname")
        node = cls.replace(".", "/") + ".py::" + name
        node = node.replace("tests/test_storage_slot_reconciliation.py", "tests/storage_service/test_storage_slot_reconciliation.py")
        if path.stem in ["boundary","boundary2"]: node="boundary.py::"+name
        if path.stem == "ui":
            node = "src/web_admin/" + cls + "::" + name
        if path.stem in ["phase", "direct", "faults", "receipts"]:
            node = path.stem + ".py::" + name
        if name == "test_operation_evidence":
            node = "tests/commander/admission/test_operation.py::" + name
        add(
            path.stem,
            node,
            "FAIL"
            if item.find("failure") is not None
            else "ERROR"
            if item.find("error") is not None
            else "SKIP"
            if item.find("skipped") is not None
            else "PASS",
            item.get("time"),
        )
for name in [
    "ctrl07seq450","ctrl07seq250","ctrl07Setup","ctrl07revSetup","ctrl08Setup","iec104Setup","modbusSetup","adsSetup",
    "ctrl07rev",
    "iec104",
    "modbus",
    "ads",
    "ctrl07",
    "ctrl08","ctrl08b",
    "threeSetup","threeSetup2","threeSetup3","threeSetup4","three",
    "browser","playwright",
]:
    if not (r / (name + ".rc")).is_file():
        continue
    log = (r / (name + ".log")).read_text()
    node = (
        "Playwright::real_backend"
        if name == "browser" else "Playwright::mock_navigation" if name=="playwright"
        else (r / (('three' if name.startswith('threeSetup') else name.removesuffix('Setup')) + ".allow")).read_text().strip()
    )
    if name.startswith("ctrl07seq"):node+="[ordered-"+name[-3:]+"]"
    if name.startswith("ctrl07rev"):node+="[reverse-order]"
    m = re.search(r"1 (passed|failed|error|skipped).*?(\d+\.\d+)s", log)
    add(
        name,
        node,
        "BLOCKED"
        if name.startswith("threeSetup") or name.endswith("Setup") or "10047" in log and "insufficient storage" in log
        else "PASS"
        if m and m[1] == "passed" and (r / (name + ".rc")).read_text().strip() == "0"
        else "FAIL",
        m[2] if m else "-",
    )
rows.sort(key=lambda row: (r / (row[0] + ".log")).stat().st_mtime)


def write(name, items):
    with (o / (name + ".tsv")).open("w") as f:
        for row in items:
            print(*row, sep="\t", file=f)


write("attempts", rows)
nodes = defaultdict(list)
for _, node, status, _ in rows:
    nodes[node].append(status)
write(
    "nodes",
    [
        (node, v[0], v[-1], len(v), v.count("FAIL"), v.count("BLOCKED"))
        for node, v in sorted(nodes.items())
    ],
)
print(
    len(rows), Counter(row[2] for row in rows), len(nodes), Counter(v[-1] for v in nodes.values())
)
write(
    "runs",
    [
        (
            p.stem,
            p.read_text().strip(),
            hashlib.sha256(p.with_suffix(".log").read_bytes()).hexdigest(),
        )
        for p in sorted(r.glob("*.rc"))
        if p.with_suffix(".log").exists()
    ],
)
