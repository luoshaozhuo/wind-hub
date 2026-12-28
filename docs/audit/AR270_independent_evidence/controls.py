"""导出固定字段的本轮演练断言与不含令牌的物理结果。"""

import gzip, json, sys, shutil
from pathlib import Path

root, out = map(Path, sys.argv[1:])
for stage, profile in [
    ("targeted", "gates"),
    ("targeted2", "reobserve"),
    ("targeted6", "g1fixed"),
] + [(f"targeted{i}", f"isolated{i}") for i in range(7, 11)]:
    src = root / profile
    file = src / (stage + ".paths")
    if not file.exists():
        continue
    dest = out / stage
    dest.mkdir(exist_ok=True)
    if (src / "events.jsonl").exists():
        name = {"targeted2": "before", "targeted6": "after"}.get(stage, stage)
        with gzip.open(out / f"g1-{name}.jsonl.gz", "wt") as stream:
            for line in (src / "events.jsonl").open():
                a = json.loads(line)
                if "description" in a:
                    a["description"] = a["description"].split(" reason=")[0]
                print(json.dumps(a), file=stream)
    for folder in file.read_text().splitlines():
        for pattern in (
            "ctrl07-*.json",
            "ctrl08-*.json",
            "xmod-004-*.json",
            "dcems-real-control.json",
        ):
            for p in Path(folder).rglob(pattern):
                shutil.copyfile(p, dest / p.name)
