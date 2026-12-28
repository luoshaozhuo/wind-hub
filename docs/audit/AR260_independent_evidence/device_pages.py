"""逐台核查隔离 D12 原始 DG 页，不将 DG 页数当作远端出口命中。"""

from pathlib import Path
import sys, csv, json, gzip, collections, hashlib

base, out = map(Path, sys.argv[1:])
with (out / "capacity-devices.tsv").open("w") as dst:
    w = csv.writer(dst, delimiter="\t", lineterminator="\n")
    w.writerow(
        "source devices device pages samples distinct_ids duplicate_in_page first_time last_time point_ids_sha256".split()
    )
    for f in sorted(base.rglob("test_capacity-*/recordings/*.jsonl.gz")):
        samples = collections.Counter()
        pages = collections.Counter()
        dup = collections.Counter()
        ids = collections.defaultdict(set)
        first = {}
        last = {}
        with gzip.open(f, "rb") as stream:
            for line in stream:
                seen = collections.defaultdict(set)
                for r in json.loads(line)["points"]:
                    d = r["device_id"]
                    pt = r["point_id"]
                    first.setdefault(d, r["source_time"])
                    last[d] = r["source_time"]
                    samples[d] += 1
                    dup[d] += pt in seen[d]
                    seen[d].add(pt)
                    ids[d].add(pt)
                pages.update(seen.keys())
        print(
            f.name,
            len(ids),
            sum(samples.values()),
            collections.Counter(map(len, ids.values())),
            sum(dup.values()),
        )
        for d in sorted(ids):
            w.writerow(
                [
                    f.name,
                    len(ids),
                    d,
                    pages[d],
                    samples[d],
                    len(ids[d]),
                    dup[d],
                    first[d],
                    last[d],
                    hashlib.sha256("\n".join(sorted(ids[d])).encode()).hexdigest(),
                ]
            )
