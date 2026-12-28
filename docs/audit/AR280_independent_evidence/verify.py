"""复核已脱敏的工业写、质量、历史责任和节点计数。"""

import csv
import datetime
import gzip
import struct
from collections import Counter, defaultdict
from pathlib import Path

base = Path(__file__).parent


def read(p):
    with gzip.open(p, "rt") if p.suffix == ".gz" else p.open() as f:
        yield from csv.reader(f, delimiter="\t")


def ns(t):
    return round(datetime.datetime.fromisoformat(t).timestamp() * 1e9)


for case in [".", "faultten", "blocked", "healthy"]:
    d = base / case
    frames = Counter(tuple(r) for r in read(d / "fc16.tsv"))
    commands = list(read(d / "commands.tsv"))
    pairs = {k: v for k, *v in read(d / "paired.tsv")}
    batches = defaultdict(set)
    assert len(pairs) == sum(x[8] == "SUCCEEDED" for x in commands)
    assert len(commands) == len({z[2] for z in commands})
    for phase, rid, cid, dev, point, value, t, u, state, result, model, step, _gen in commands:
        if state != "SUCCEEDED":
            assert case == "healthy" and phase == "warmup"
            if state == "INTERRUPTED":
                assert (result, model, step) == ("NOT_SENT", "UNKNOWN", "0")
            else:
                assert (dev, state, result, model, step) == (
                    "WTG_SIM04",
                    "UNKNOWN",
                    "UNKNOWN",
                    "APPLIED",
                    "237",
                )
                late_end = ns(u)
                late_start = ns(t)
            continue
        assert (state, result, model) == ("SUCCEEDED", "CONFIRMED_SUCCESS", "APPLIED")
        port, client, ip, tx, header, s, e = pairs[cid]
        assert ns(t) <= int(s) <= int(e) <= ns(u)
        assert int(port) == (15321 if dev.endswith("01") else 15400 + int(dev[-2:]))
        assert header == "0110" + ("0005" if "reactive" in point else "0001") + "0002"
        for stamp, source, target, addr, body in [
            (
                s,
                client,
                port,
                ip,
                "0000000b" + header + "04" + struct.pack(">f", float(value)).hex(),
            ),
            (e, port, client, ip[8:] + ip[:8], "00000006" + header),
        ]:
            hits = [
                x for x in frames if x[:4] == (stamp, addr, source, target) and x[5] == tx + body
            ]
            assert len(hits) == 1 and frames.pop(hits[0]) == 1
        batches[phase, rid].add((dev, point))
        if case == "blocked":
            assert dev != "WTG_SIM10"
    if case == "healthy":
        (request, ack) = sorted(frames)
        assert request[2:4] == ack[3:1:-1] and request[3] == "15404"
        assert request[5] == "00040000000b0110000500020400000000"
        assert ack[5] == "000400000006011000050002"
        assert late_start <= int(request[0]) <= late_end < int(ack[0])
        print("late ACK ns", int(ack[0]) - late_end)
    else:
        assert not frames
    print(
        case,
        Counter((a, len(z)) for (a, b), z in batches.items()),
        Counter(x[4] for x in read(d / "quality.tsv")),
    )
    if case != ".":
        print(Counter((z[4], z[7]) for z in read(d / "allocation.tsv")))
o = base / "offline"
dest = Counter((r[0], r[2]) for r in read(o / "kafka.tsv.gz"))
counts = Counter()
for b, _seq, _dev, _t, _k, _n, lev, got in read(o / "records.tsv.gz"):
    assert dest.pop((b, lev), 0) == int(got)
    counts[got] += 1
assert not dest
print("Kafka", counts, "snapshot", Counter((z[3], z[5]) for z in read(o / "snapshot.tsv.gz")))
print("latest", Counter(z[4] for z in read(base / "nodes.tsv")))
print("ack/target", Counter((r[2], r[3]) for r in read(o / "ack.tsv.gz")))
frames = [bytes.fromhex(r[3]) for r in read(base / "iec104.tsv")]
assert [
    (m[6], m[8], int.from_bytes(m[10:12], "little"), int.from_bytes(m[12:15], "little"), m[-1])
    for m in frames
] == [(50, c, 1, 2001, q) for c, q in [(6, 128), (7, 128), (6, 0), (7, 0)]]
assert len({r[15:19] for r in frames}) == 1
print("IEC104 select / execute ACT_CON, no ACT_TERM recorded")
