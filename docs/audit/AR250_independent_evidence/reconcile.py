"""将冷启动后的源键、显式 ACK、Kafka 实际偏移及历史持久化身份逐键关联。"""

import sys, csv, gzip, re
from collections import defaultdict, Counter
from pathlib import Path
from datetime import datetime

d, out = map(Path, sys.argv[1:])
begin = int((d / "B/BEGIN").read_text()) // 1000


def us(t):
    a = datetime.fromisoformat(t)
    return int(a.timestamp()) * 1000000 + a.microsecond


ack = defaultdict(list)
for line in (d / "B/log/sink").open():
    m = re.search(
        r"AckSync stream=WH_HISTORY seq=(\d+) consumer=(\w+) attempt=(\d+)", line
    )
    if m:
        ack[m[1]].append(m[2] + "@" + m[3])
batches = {}
source = {}
kafka = {}
times = Counter()
for line in (d / "cold/reread").open():
    t = line.split()
    if t[0] == "J":
        batches[t[1]] = t[2]
    if t[0] == "P" and begin <= us(t[3]) < begin + 600000000:
        seq, dev = t[1:3]
        stamp = us(t[3])
        slot = (stamp - begin) // 100000
        batch = batches[seq]
        assert batch not in source
        source[batch] = seq, dev, stamp, slot
        times[dev, slot] += 1
    if t[0] == "K" and begin <= us(t[8]) < begin + 600000000:
        key = t[7], t[1], t[6]
        assert key not in kafka
        kafka[key] = t
meta = {}
td = Counter()
for line in (d / "cold/restart.history").open():
    t = line.split()
    if t[0] == "metadata":
        meta[t[1]] = t[2:]
    if t[0] == "td":
        td[t[1], t[2], int(t[3])] += 1
counts = Counter()
with gzip.open(out / "responsibility.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t")
    for batch, (seq, dev, stamp, slot) in sorted(source.items()):
        targets = [("windhub-history", "protocol"), ("windhub-history", "business")]
        if dev.startswith("WTG"):
            targets.append(("windhub-evaluation", "business"))
        consumers = ack[seq]
        counts["ack_count_" + str(len(consumers))] += 1
        for topic, level in targets:
            if (batch, topic, level) not in kafka:
                counts["missing_" + level] += 1
                w.writerow(
                    [
                        batch,
                        seq,
                        dev,
                        stamp,
                        slot,
                        ",".join(consumers),
                        topic,
                        level,
                        "",
                        "",
                        "MISSING",
                    ]
                )
                continue
            row = kafka.pop((batch, topic, level))
            assert row[5] == dev and us(row[8]) == stamp
            if topic == "windhub-history":
                assert (
                    meta[row[10]] == [row[4], topic, row[2], row[3]]
                    and td[dev, level, stamp] == 1
                )
            counts[topic, level] += 1
            w.writerow(
                [
                    batch,
                    seq,
                    dev,
                    stamp,
                    slot,
                    ",".join(consumers),
                    topic,
                    level,
                    row[2],
                    row[3],
                    row[10],
                ]
            )
assert not kafka
print(len(source), len(times), Counter(times.values()), counts)
