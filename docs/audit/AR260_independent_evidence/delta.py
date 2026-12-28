"""标出跨候选改名或消失的节点，未识别的节点不得套用历史通过。"""

from pathlib import Path
import csv
from collections import Counter

root = Path(__file__).parent


def records(file):
    with (root / file).open() as stream:
        return {x["nodeid"]: x for x in csv.DictReader(stream, delimiter="\t")}


old = records("allprior.tsv")
new = records("nodes.tsv")
with (root / "delta.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow("node AR250 AR260 latest".split())
    for n in sorted(old.keys() | new.keys()):
        w.writerow(
            [
                n,
                old.get(n, {}).get("AR250", "NEW"),
                new.get(n, {}).get("result", "ABSENT"),
                new.get(n, {}).get("latest", "ABSENT"),
            ]
        )
print("added", len(new.keys() - old.keys()), "absent", len(old.keys() - new.keys()))
print(
    Counter(
        (v["AR250"], new.get(n, {}).get("result", "ABSENT")) for n, v in old.items()
    )
)
