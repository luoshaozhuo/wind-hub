"""以独立 JetStream 样本 ID 对齐 Redis SET/MGET 和实际应答。MGET 只作观察请求旁证。"""

from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
import bisect, sys, csv, json, gzip, re, ast

root, out = map(Path, sys.argv[1:3])


def ns(t):
    if t is None:
        return None
    d = datetime.fromisoformat(t)
    return int(d.timestamp()) * 10**9 + d.microsecond * 1000


for name in sys.argv[3:]:
    d = root / name
    o = out / name
    sets = {}
    reads = defaultdict(list)
    seen = Counter()
    with gzip.open(d / "redis.gz", "rt") as f:
        for line in f:
            t = int(Decimal(line.split()[0]) * 10**9)
            if '"SET"' in line:
                raw = json.loads(line.split('"SET" ', 1)[1].split(" ", 1)[1].split(' "PXAT"')[0])
                obj = json.loads(raw)
                sets[obj["sample_id"]] = t
            elif '"MGET"' in line:
                keys = re.findall(r':(WTG_SIM\d+):(readback_active|readback_reactive)"', line)
                seen[len(keys)] += 1
                for k in keys:
                    reads[k].append(t)
    samples = defaultdict(list)
    with gzip.open(o / "samples.tsv.gz", "wt") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        for line in (d / "B/grab").open():
            if not line.startswith("I ") or "readback_" not in line:
                continue
            _, seq, dev, s = line.split(" ", 3)
            a = json.loads(s)
            pt = a["point_id"]
            if pt not in ("readback_active", "readback_reactive"):
                continue
            sid = a["sample_id"]
            t = ns(a["sample_time"])
            samples[dev, pt].append((t, a["value"], a["quality"], sets.get(sid), sid))
            w.writerow(
                [
                    seq,
                    dev,
                    pt,
                    t,
                    ns(a["receive_time"]),
                    sid,
                    a["value"],
                    a["quality"],
                    sets.get(sid),
                ]
            )
    for v in samples.values():
        v.sort(key=lambda x: x[0])
    reasons = {}
    for line in (d / "B/all.log").open():
        if line[0].isdigit() and '"event_type": "FEEDBACK"' in line:
            a = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
            reasons[a["command_id"]] = a.get("feedback_reason")
    stats = Counter()
    with (
        gzip.open(o / "timing.tsv.gz", "rt") as f,
        gzip.open(o / "match.tsv.gz", "rt") as g,
        gzip.open(o / "join.tsv.gz", "wt") as h,
    ):
        w = csv.writer(h, delimiter="\t", lineterminator="\n")
        w.writerow(
            [
                "command",
                "phase",
                "device",
                "point",
                "complete",
                "limit",
                "first_seen",
                "redis_set",
                "mget",
                "sample",
                "status",
                "reason",
                "evidence",
            ]
        )
        for r, m in zip(
            csv.DictReader(f, delimiter="\t"), csv.reader(g, delimiter="\t"), strict=True
        ):
            k = r["command"]
            assert k == m[1]
            dev, pt = m[2:4]
            v = float(m[4])
            lo = int(r["completion"])
            hi = lo + 500000000
            rows = samples[dev, pt]
            i = bisect.bisect_left(rows, lo, key=lambda x: x[0])
            good = [
                a
                for a in rows[i : i + 10]
                if lo <= a[0] <= hi and a[2] == "good" and abs(a[1] - v) <= abs(v) * 2**-24
            ]
            times = reads[dev, pt]
            sample = good[0] if good else None
            rd = None
            for a in good:
                if a[3] and a[3] <= hi:
                    sample = a
                    idx = bisect.bisect_left(times, a[3])
                    if idx < len(times) and times[idx] <= hi:
                        rd = times[idx]
                        break
            label = (
                "not_successful"
                if r["state"] != "SUCCEEDED"
                else "no_matching_sample"
                if not sample
                else "no_set_in_window"
                if not sample[3] or sample[3] > hi
                else "no_read_after_set"
                if not rd
                else "read_requested"
            )
            if r["phase"] == "main":
                stats[r["feedback"], label] += 1
            w.writerow(
                [
                    k,
                    r["phase"],
                    dev,
                    pt,
                    lo,
                    hi,
                    sample[0] if sample else None,
                    sample[3] if sample else None,
                    rd,
                    sample[4] if sample else None,
                    r["feedback"],
                    reasons.get(k),
                    label,
                ]
            )
    print(name, stats, "MGET", seen, flush=True)
