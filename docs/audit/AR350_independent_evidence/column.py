"""对读 TDengine 风机一号桨距角业务与协议列。"""

import sys
from pathlib import Path

d = Path(sys.argv[1])
v = {}
for s in (d / "cols").read_text().splitlines():
    if s.startswith("column "):
        _, level, col, t, value = s.split()
        assert "blade_1_pitch_angle" in col
        assert level not in v.setdefault(t, {})
        v[t][level] = value
with (Path(__file__).parent / d.name / "columns.tsv").open("w") as f:
    for t, r in sorted(v.items()):
        print(t, r.get("business", "-"), r.get("protocol", "-"), sep="\t", file=f)
print(
    len(v),
    sum(len(r) == 2 for r in v.values()),
    sum(len(r) == 2 and r["business"] != r["protocol"] for r in v.values()),
)
