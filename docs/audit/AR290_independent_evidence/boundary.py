"""保留停机、围栏、超时及 EE 复算的必要字段。"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

r = Path(sys.argv[1])
o = Path(__file__).parent
for name in ["healthy", "blocked", "reentry", "final", "normal", "kill", "recover"]:
    d = r / name
    dest = o / name
    if not dest.is_dir():
        continue
    with (dest / "diagnostics.tsv").open("w") as f:
        for a in ("first.log", "sink.final", "commander.log", "collector.log", "sink.log"):
            if not (d / a).is_file():
                continue
            n = Counter()
            for line in (d / a).open():
                m = re.search(
                    r"(Write interrupted device=[\w ._=-]+"
                    r"|Handoff retains \d+ producer close operations until exit"
                    r"|Reliable snapshot contains \d+ unconfirmed records"
                    r"|Sink (?:reliable|realtime) previous I/O not released"
                    r"|Unclosed AIOKafkaProducer"
                    r"|Task was destroyed but it is pending"
                    r"|history loss reason=\w+|late=True)",
                    line,
                )
                if not m:
                    continue
                k = m[0]
                n[k] += 1
                if n[k] == 1:
                    print(a, line.split()[0], k, sep="\t", file=f)
            for k, v in n.items():
                print(a, "total", k, v, sep="\t", file=f)
        for a in ("list", "trial", "again"):
            if not (d / a).is_file():
                continue
            for line in (d / a).open():
                if not line.startswith("{"):
                    continue
                j = json.loads(line)
                if "state" not in j:
                    continue
                print(
                    a,
                    j.get("key", {}).get("task_id", "-"),
                    j["state"],
                    j.get("reason", "-"),
                    sep="\t",
                    file=f,
                )
