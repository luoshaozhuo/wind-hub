"""只读复核窗口内每个点的身份和质量，保留在线与回放裁决。"""

from pathlib import Path
import sys, json, gzip, csv, collections, hashlib

main, out = map(Path, sys.argv[1:])


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


for s, w in [("A", "dcems"), ("B", "em")]:
    d = main / s
    dest = out / s
    live = main / ("ar250s" + s.lower() + "live")
    cfg = dict(
        config_hash=(live / "config_hash.txt").read_text().strip(),
        candidate=sha(main / w / "configuration.sqlite3"),
        mounted=sha(live / "configuration.sqlite3"),
        feedback=json.loads((main / w / "manifest.json").read_text())["feedback"],
    )
    (dest / "configuration.json").write_text(json.dumps(cfg, indent=2))
    with gzip.open(dest / "slots.tsv.gz", "rt") as f:
        expected = {r[0]: r for r in csv.reader(f, delimiter="\t")}
    counts = collections.Counter()
    seen = set()
    with gzip.open(dest / "values.tsv.gz", "wt") as f:
        wr = csv.writer(f, delimiter="\t", lineterminator="\n")
        for l in (d / "grab").open():
            if not l.startswith("V "):
                continue
            _, seq, dev, raw = l.split(" ", 3)
            a = json.loads(raw)
            key = a["sample_id"]
            b = key.split(".")[0]
            if b not in expected:
                continue
            assert dev == expected[b][1]
            counts[a["quality"]] += 1
            counts["repeat"] += key in seen
            seen.add(key)
            wr.writerow(
                [
                    key,
                    dev,
                    a["point_id"],
                    a["sample_time"],
                    a.get("source_time"),
                    a.get("value"),
                    a["quality"],
                ]
            )
    print(s, counts, len(seen), sum(len(r[5]) for r in expected.values()))
    with (dest / "ee.tsv").open("w") as f:
        wr = csv.writer(f, delimiter="\t", lineterminator="\n")
        wr.writerow("file device start end verdict reason event".split())
        for path in sorted(d.glob("[0-9]*-*.log")):
            for line in path.open():
                a = json.loads(line)
                if a.get("state") in ("FAILED", "COMPLETED"):
                    wr.writerow(
                        [
                            path.name,
                            a["request"]["task_id"],
                            "",
                            "",
                            a["state"],
                            a.get("reason"),
                            "-",
                        ]
                    )
                for i in a.get("items", []):
                    wr.writerow(
                        [
                            path.name,
                            i["target_id"],
                            i["window"]["start"],
                            i["window"]["end"],
                            i["original_verdict"],
                            i.get("reason"),
                            i["event_id"],
                        ]
                    )
