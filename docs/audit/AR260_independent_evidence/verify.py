"""在证据目录离线复核摘要、去重结果、采集槽、Kafka 身份、模型步和正式容量。"""

import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent


def rows(name):
    p = root / name
    with gzip.open(p, "rt") if name.endswith(".gz") else p.open() as f:
        yield from csv.reader(f, delimiter="\t")


for line in (root / "SHA256SUMS").read_text().splitlines():
    digest, name = line.split("  ", 1)
    assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
for name, total in [
    ("nodes", int((root / "inventory.count").read_text())),
    ("issues26", 26),
    ("issues29", 29),
    ("issues24", 24),
    ("previous95", 95),
    ("issues28", 28),
    ("comparison", 96),
]:
    it = rows(name + ".tsv")
    fields = next(it)
    data = list(it)
    assert len(data) == len({r[0] for r in data}) == total
    print(
        name,
        Counter(
            row[fields.index("AR260" if name == "comparison" else "result")]
            for row in data
        ),
    )
for s in "AB":
    a = json.loads((root / s / "summary.json").read_text())
    source = list(rows(s + "/slots.tsv.gz"))
    assert a["elapsed_ns"] >= 600000000000
    assert (
        len(source)
        == len({r[0] for r in source})
        == len({(r[1], int(r[2])) for r in source})
        == 60000
    )
    assert Counter(r[1] for r in source) == a["slots"]
    assert sum(set(r[5]) != {"g"} for r in source) == a["non_good"]
    expected = {
        (dev, "windhub-history", level, b)
        for b, dev, *_ in source
        for level in ("business", "protocol")
    }
    expected.update(
        (dev, "windhub-evaluation", "business", b)
        for b, dev, *_ in source
        if dev.startswith("WTG")
    )
    for row in rows(s + "/kafka.tsv.gz"):
        expected.remove(tuple(row[:4]))
    assert not expected
    commands = {r[0]: r for r in rows(s + "/commands.tsv.gz")}
    assert len(commands) == a["commands"]
    acts = list(rows(s + "/execution.tsv.gz"))
    assert len({r[0] for r in acts}) == len(acts)
    assert sum(int(r[4]) >= int(r[5]) for r in acts) == a["counts"]["late"]
    assert all(r[0] in commands for r in acts)
    steps = {
        (g, int(i)): (int(t), int(slot), int(only))
        for g, i, t, slot, only, *_ in rows(s + "/steps.tsv.gz")
    }
    assert all(
        (t - a["start_ns"]) // 100000000 == slot for t, slot, _ in steps.values()
    )
    assert all((r[1], int(r[2])) in steps for r in acts)
    print(s, len(source), len(commands), len(acts), Counter(r[12] for r in acts))
for path in sorted((root / "capacity").glob("*.json")):
    cap = json.loads(path.read_text())
    assert (
        cap["produced"] == cap["final"]["persisted"] == cap["final_committed"] == 180000
    )
    assert (
        cap["final"]["points"] == 90000000 and cap["steady_rates"]["persisted"] >= 285
    )
    print(path.name, cap["steady_rates"]["persisted"])
for s in "AB":
    x = json.loads((root / s / "independent.json").read_text())
    assert x["window_generations"] == [x["generation"]]
    conf = json.loads((root / s / "configuration.json").read_text())
    assert list(x["revisions"]) == [conf["config_hash"]]
    feedback = conf["feedback"]
    assert len(feedback["points"]) == {"A": 15, "B": 6}[s]
    assert (
        hashlib.sha256(
            json.dumps(feedback["points"], sort_keys=True).encode()
        ).hexdigest()
        == feedback["digest"]
    )
    terminal = {r[0]: r for r in rows(s + "/commands.tsv.gz")}
    seen = set()
    group = Counter()
    for r in rows(s + "/feedback.tsv.gz"):
        assert r[0] not in seen
        seen.add(r[0])
        t = terminal[r[0]]
        group[t[6], t[8], r[8]] += 1
        if r[8] == "CONFIRMED":
            assert r[13] == "1"
    assert seen == terminal.keys()
    print(s, group)
    archive = {v["restart.t"]["instance"]: v["produced"] for v in x["archive"].values()}
    keys = {(i, j) for i, n in archive.items() for j in range(1, n + 1)}
    for i, j, e, n, k in rows(s + "/archive-keys.tsv.gz"):
        assert e and n == "3" and k == "1"
        keys.remove((i, int(j)))
    assert not keys
print("archive identities verified")
targets = set()
slots = {}
for r in rows("cold/responsibility.tsv.gz"):
    b, seq, dev, t, slot, ack, topic, level, partition, offset, key = r
    assert slots.setdefault((dev, slot), b) == b
    assert (b, topic, level) not in targets
    targets.add((b, topic, level))
assert len(targets) == 138000 and len(slots) == len(set(slots.values())) == 60000
assert len(list((root / "capacity").glob("*.json"))) == 1
lost = Counter()
for r in rows("cold/responsibility.tsv.gz"):
    if r[-1] == "MISSING":
        assert len(r[5].split(",")) == 2
        lost[r[7]] += 1
assert not lost
print("cold losses", lost)
for s in "AB":
    print(s, "decoded quality", Counter(r[6] for r in rows(s + "/values.tsv.gz")))
for name, total in (("offstart", 16786),):
    pairs = set()
    for r in rows(name + "/keys.tsv.gz"):
        assert r[-2:] == ["1", "1"]
        assert (r[0], r[6]) not in pairs
        pairs.add((r[0], r[6]))
    assert len(pairs) == total
    print(name, len(pairs))
offline = Counter(tuple(r[-2:]) for r in rows("offline-td/keys.tsv.gz"))
assert offline == {("1", "1"): 15887, ("0", "0"): 26805}, offline
print("offline including forced stop", offline)
