"""独立区分暂停目标值、恢复后同址异值和确切的命令回执。"""

import json, struct
from collections import Counter
from pathlib import Path

for p in sorted(Path(__file__).parent.glob("targeted*/ctrl08-ingress.json")):
    a = json.loads(p.read_text())
    frames = a["target_frames"]
    steps = json.loads(p.with_name("ctrl08-steps.json").read_text())
    print(
        p.parent.name,
        a["api_code"],
        a["vendor_writes_during_pause"],
        a["vendor_writes_after_resume"],
        Counter(struct.unpack(">f", bytes.fromhex(x["words"]))[0] for x in frames),
        len(a["target_request_ids"]),
        Counter(c.get("dg_state") for r in a["receipts"] for c in r.get("commands", [])),
        Counter(x[2] for x in steps),
    )
for p in sorted(Path(__file__).parent.glob("targeted*/ctrl07-execution.json")):
    a = json.loads(p.read_text())
    if "physical_writes" not in a:
        continue
    print(p.parent.name, [x["watts"] for x in a["physical_writes"]])
