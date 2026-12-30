"""仅提取异常项的上下文及 Redis 缺口前后三个观测。"""

import collections
import gzip
import json
import os
import sys
from pathlib import Path

from audit_lines import lines

for m in sys.argv[1:]:
    d = Path(__file__).parent / m
    p = Path(os.environ["W"]) / "pub" / m
    ids = {json.loads(x)["command"][2] for x in lines(d / "exceptions.jsonl.gz")}
    with gzip.open(d / "context.gz", "wt") as f:
        for n in ["match.tsv", "chain.tsv.gz", "versions.tsv.gz"]:
            with gzip.open(p / n, "rt") if n.endswith(".gz") else open(p / n) as rows:
                for line in rows:
                    if line.split("\t", 1)[0] in ids:
                        print(n, line, end="", file=f)
        if (p / "inputs.tsv.gz").exists():
            history = collections.defaultdict(lambda: collections.deque(maxlen=3))
            remaining = collections.Counter()
            for line in lines(p / "inputs.tsv.gz"):
                x = line.split("\t")
                k = tuple(x[5:7])
                if x[7] == "NIL":
                    for prev in history[k]:
                        print("previous", prev, end="", file=f)
                    print("nil", line, end="", file=f)
                    remaining[k] = 3
                elif remaining[k]:
                    print("next", line, end="", file=f)
                    remaining[k] -= 1
                history[k].append(line)
    print(m, len(ids))
