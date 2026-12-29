"""逐场复算固定控制槽、执行、协议、四类时效和所有跨界记录。"""

import collections
import csv
import gzip
import io
import json
import math
import tarfile
from pathlib import Path

root = Path(__file__).parent
stages = ["request", "return", "now", "P", "Q"]
pooled = {s: [] for s in stages}


def stats(v):
    a = sorted(v)
    return (
        [len(v)]
        + [
            round(a[math.ceil(q * len(a)) - 1] / 1e6, 4) if a else None
            for q in (0.5, 0.90, 0.95, 0.99, 0.999, 1)
        ]
        + [sum(x >= i * 1000000 for x in a) for i in range(100, 501, 100)]
    )


def run(t):
    name = t.name.split("/")[-1].split(".")[0]

    def raw(k):
        f = t.extractfile(k)
        if k.endswith(".gz"):
            f = gzip.GzipFile(fileobj=f)
        return f.read().decode()

    def rows(k):
        return csv.reader(io.StringIO(raw(k)), delimiter="\t")

    b = int(raw("BEGIN"))
    assert int(raw("END")) == b + 60_000_000_000 and b == int(raw("ANCHOR")) + 6_000_000_000
    cmds = {r[2]: r for r in rows("commands.tsv")}
    wired = collections.Counter(r[0] for r in rows("paired.tsv"))
    chain = {x[0]: x for x in rows("chain.tsv.gz")}
    use = {(int(r[0]), r[1]): int(r[6]) for r in rows("use.tsv")}
    c = collections.Counter()
    want = {(i, f"WTG_SIM{d:02}", a) for i in range(300) for d in range(1, 11) for a in "PQ"}
    seen = set()
    sl = set()
    got = set()
    slot_id = {}
    for r in rows("internal.tsv.gz"):
        ix = (int(r[2]) - b) // 200000000
        assert 0 <= ix < 300 and ix == int(r[3])
        c["multi"] += ix in sl
        sl.add(ix)
        slot_id[int(r[1])] = ix
        decision = json.loads(r[6])[0][1]
        c["cycle_error"] += bool(decision.get("errors"))
        c["no_candidate"] += decision["decision"] == "NO_VALID_CANDIDATE"
        c["late_claim"] += decision["claimed_monotonic"] >= decision["deadline_monotonic"]
        c["skipped"] += decision["skipped_before"]
        c["incomplete"] += sum(int(decision.get(k + "_incomplete", 0)) for k in "pq")
        for cid in filter(None, r[7].split(",")):
            cmd = cmds[cid]
            axis = "Q" if "reactive" in cmd[4] else "P"
            key = ix, cmd[3], axis
            c["duplicate"] += int(cid in seen or key in got)
            c["extra"] += int(key not in want or key in got)
            seen.add(cid)
            got.add(key)
            c[axis] += 1
            c["accepted"] += 1
            c["wired"] += wired[cid] == 1
            c["success"] += cmd[8] == "SUCCEEDED"
            c["applied"] += cmd[10] == "APPLIED"
            x = chain[cid]
            deadline, step, install = map(int, x[7:10])
            c["late_install"] += install > deadline
            c["unknown_install"] += not (deadline and install and step == int(cmd[11]))
    c["missing"] = len(want - got)
    c["slots"] = len(sl)
    times = {s: [] for s in stages}
    reads = collections.defaultdict(set)
    for r in rows("inputs.tsv.gz"):
        k = int(r[1])
        assert slot_id[k] == int(r[0])
        reads[k].add(tuple(r[5:7]))
        c["keys"] += 1
        if r[7] == "NIL":
            c["nil"] += 1
            continue
        c["non_good"] += r[7] != "good"
        stamp = int(r[9])
        ages = [int(x) - stamp for x in r[2:5]]
        for axis in "pq":
            t = use.get((k, axis))
            ages.append(t - stamp if t else None)
        for s, a in zip(stages, ages, strict=False):
            if a is not None:
                times[s].append(a)
        if max(a for a in ages if a is not None) >= 500000000:
            print("BOUNDARY", name, r[0], r[5], r[6], *ages)
    c["unobserved"] = 300 - sum(len(x) == 167 for x in reads.values())
    for s, v in times.items():
        pooled[s].extend(v)
    print(
        name,
        json.dumps(dict(c), sort_keys=True),
        json.dumps({s: stats(v) for s, v in times.items()}),
    )


for p in sorted(root.glob("*.tar.gz")):
    with tarfile.open(p) as t:
        run(t)
print("TOTAL", json.dumps({s: stats(v) for s, v in pooled.items()}))
