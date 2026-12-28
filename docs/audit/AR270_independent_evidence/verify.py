"""在报告证据根独立核对摘要、原始节点事件、分相命令与双层历史责任。"""

from pathlib import Path
import hashlib, gzip, csv, collections, json

root = Path(__file__).resolve().parent
if (root / "SHA256SUMS").exists():
    seen = set()
    for l in (root / "SHA256SUMS").read_text().splitlines():
        h, n = l.split("  ", 1)
        p = root / n
        assert p.is_relative_to(root) and not p.is_symlink() and p not in seen
        seen.add(p)
        with p.open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == h, n
    assert seen == {p for p in root.rglob("*") if p.is_file() and p.name != "SHA256SUMS"}
    print("digests", len(seen))


def rows(p):
    with gzip.open(p, "rt") if p.suffix == ".gz" else p.open() as f:
        yield from csv.reader(f, delimiter="\t")


for base in (root / "previous", root):
    for p in sorted(base.glob("*/records.tsv.gz")):
        ids = set()
        c = collections.Counter()
        for b, seq, dev, t, k, n, level, got in rows(p):
            assert (b, level) not in ids and level in ("protocol", "business")
            ids.add((b, level))
            c[int(got)] += 1
        assert len(ids) == 2 * len({b for b, l in ids})
        print(p.relative_to(root), len(ids), c)
        if base != root:
            assert c == {0: 26805, 1: 15887}
    for p in sorted(base.glob("trial*/all.tsv.gz")):
        c = collections.Counter()
        b = collections.Counter()
        timeout = collections.Counter()
        seen = set()
        for phase, t, k, r, d, axis, v, s, err, fb, actual, step, g in rows(p):
            assert k not in seen
            seen.add(k)
            c[phase, s, fb, actual] += 1
            if phase == "main":
                b[r] += 1
                if fb == "TIMEOUT":
                    timeout[d] += 1
        print(
            p.relative_to(root),
            len(b),
            sum(b.values()),
            collections.Counter(b.values()),
            sum(timeout.values()),
            timeout,
            "unknown",
            sum(n for (ph, s, fb, a), n in c.items() if s == "UNKNOWN"),
        )
        if base != root and p.parent.name == "trialtenc":
            assert (len(b), sum(b.values()), sum(timeout.values())) == (58, 1158, 104)
for name in ("A", "B"):
    d = root / name
    meta = json.loads((d / "summary.json").read_text())
    gen = json.loads((d / "independent.json").read_text())["generation"]
    assert meta["elapsed_ns"] >= 600_000_000_000
    steps = list(
        dict.fromkeys(tuple(r[:6]) for r in rows(d / "steps.tsv.gz") if 0 <= int(r[3]) < 6000)
    )
    print(name, "steps", len(steps), collections.Counter(r[4] for r in steps))
    assert len(steps) == 12000 and {r[0] for r in steps} == {gen}
    assert all(int(y[1]) == int(x[1]) + 1 for x, y in zip(steps, steps[1:]))
    keys = {}
    quality = collections.Counter()
    for r in rows(d / "slots.tsv.gz"):
        assert r[0] not in keys
        keys[r[0]] = r[1], r[2]
        quality.update(r[5])
    assert len(keys) == len(set(keys.values())) == 60000 and sum(quality.values()) == 1788000
    destinations = set()
    for dev, topic, level, key, *_ in rows(d / "kafka.tsv.gz"):
        assert keys[key][0] == dev and (topic, level, key) not in destinations
        destinations.add((topic, level, key))
    assert collections.Counter((t, l) for t, l, k in destinations) == {
        ("windhub-history", "protocol"): 60000,
        ("windhub-history", "business"): 60000,
        ("windhub-evaluation", "business"): 18000,
    }
    commands = {}
    for r in rows(d / "commands.tsv.gz"):
        assert r[0] not in commands and r[6] == "SUCCEEDED" and r[8] == "APPLIED" and r[10] == gen
        commands[r[0]] = r[12]
    assert len(commands) == meta["commands"]
    for r in rows(d / "feedback.tsv.gz"):
        assert commands.pop(r[0]) == r[8]
        if r[8] == "CONFIRMED":
            assert r[12:14] == ["good", "1"]
    assert not commands
    print(name, quality, len(destinations), meta["counts"])
cold = collections.defaultdict(set)
for r in rows(root / "cold/responsibility.tsv.gz"):
    target = tuple(r[6:8])
    assert target not in cold[r[0]]
    cold[r[0]].add(target)
assert len(cold) == 60000 and collections.Counter(map(len, cold.values())) == {2: 42000, 3: 18000}
print("cold", len(cold), sum(map(len, cold.values())))
seen = set()
counts = collections.Counter()
attempts = 0
for n, old, worst, latest, count, history in list(rows(root / "nodes.tsv"))[1:]:
    assert n not in seen
    seen.add(n)
    if not int(count):
        assert history == "-" and latest in ("NOT_RUN", "OUT_OF_SCOPE")
        continue
    seq = [x.split(":")[-1] for x in history.split(",")]
    assert int(count) == len(seq) and seq[-1] == latest
    assert worst == ("FAIL" if "FAIL" in seq else "BLOCKED" if "BLOCKED" in seq else latest)
    counts[latest] += 1
    attempts += len(seq)
assert len(list(rows(root / "prior24.tsv"))) == 25
print("nodes", sum(counts.values()), counts, "attempts", attempts)
