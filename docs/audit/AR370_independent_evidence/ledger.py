"""从原场受限目录与既有 AR360 公开包重建逐键因果链。"""

import collections
import csv
import gzip
import io
import json
import tarfile
from datetime import datetime
from pathlib import Path

old = Path.home() / ".local/share/wind-hub/AR360.work"
evidence = Path("docs/audit/AR360_independent_evidence")


def ns(t):
    return round(datetime.fromisoformat(t).timestamp() * 1e6) * 1000


def one(m, out):
    d = old / m
    a, b, c = map(int, (d / "clock").read_text().split())
    offset = (a + c) // 2 - b
    frames = collections.defaultdict(list)
    cb = {}
    wr = {}
    with (d / "grab").open() as source:
        for line in source:
            if line.startswith("J "):
                batch = line.split()[2]
            elif line.startswith("P "):
                _, _, dev, stamp, pub, *_ = line.split()
                frames[dev].append((ns(stamp), ns(pub), batch))
    with (d / "sink.clock").open() as log:
        for line in log:
            t, _, kind, phase, *args = line.split()
            if kind == "_on_message" and phase == "end":
                cb[args[1]] = [int(args[0]), int(t)]
            if kind == "write_batch":
                if phase == "start":
                    start = int(t)
                else:
                    for key in args[1:]:
                        wr[key] = [start, int(t)]
    with tarfile.open(evidence / (m + ".tar.gz")) as tar:

        def rows(file):
            data = tar.extractfile(m + "/" + file).read()
            if file.endswith(".gz"):
                data = gzip.decompress(data)
            return csv.reader(io.StringIO(data.decode()), delimiter="\t")

        decisions = {r[3]: json.loads(r[6])[0][1] for r in rows("internal.tsv.gz")}
        missing = collections.defaultdict(list)
        for r in rows("plan.tsv.gz"):
            if r[5] == "missing":
                missing[r[0], r[3]].append(r[4])
        expiry = {tuple(r[:3]): r[3:] for r in rows("expiry.tsv")}
        prior = {}
        n = 0
        for r in rows("inputs.tsv.gz"):
            ix, _, req, ret, _, dev, pt, q = r[:8]
            if q != "NIL":
                prior[dev, pt] = r[8], int(r[9])
                continue
            value, stamp = prior[dev, pt]
            previous, deadline, over, after = expiry[req, dev, pt]
            assert (
                stamp == ns(previous) and int(deadline) == stamp // 1000000 + 500 and int(over) >= 0
            )
            decision = decisions[ix]
            trail = [
                [s, p, k, *cb.get(k, [0, 0]), *wr.get(k, [0, 0])]
                for s, p, k in frames[dev]
                if stamp < s <= ns(after)
            ]
            print(
                m,
                ix,
                dev,
                pt,
                req,
                ret,
                value,
                stamp,
                deadline,
                over,
                ns(after),
                round(decision["claimed_monotonic"] * 1e9) + offset,
                decision["decision"],
                "".join(missing[ix, dev]),
                json.dumps(trail, separators=(",", ":")),
                file=out,
                sep="\t",
            )
            n += 1
        assert len(expiry) == n
        print(m, n, sum(map(len, missing.values())))


with gzip.open(Path(__file__).with_name("nil360.tsv.gz"), "wt") as out:
    for name in ["cold1", "cold2", "healthy1"]:
        one(name, out)
