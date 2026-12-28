"""仅用公开台账核实请求、线帧与重放分母。失败给出原始计数，禁止用脚本成功代替准出。"""

import csv
import gzip
import hashlib
import struct
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

root = Path(__file__).parent


def rows(path):
    with gzip.open(path, "rt") if path.suffix == ".gz" else path.open() as f:
        yield from csv.reader(f, delimiter="\t")


for line in (root / "SHA256SUMS").read_text().splitlines():
    h, p = line.split("  ", 1)
    assert hashlib.sha256((root / p).read_bytes()).hexdigest() == h, p
for mode in ["healthy", "blocked", "reentry", "final"]:
    d = root / mode
    frames = {}
    for t, ip, src, dst, _seq, msg in rows(d / "fc16.tsv"):
        req = len(msg) == 34
        assert msg[14:16] == "10"
        endpoint = (ip, src, dst) if req else (ip[8:] + ip[:8], dst, src)
        key = (*endpoint, msg[:4], msg[12:24], req)
        assert key not in frames
        frames[key] = (int(t), msg[26:])
    ids = set()
    matched = set()
    data = list(rows(d / "commands.tsv"))
    stats = Counter()
    for (
        phase,
        _r,
        c,
        dev,
        axis,
        v,
        start,
        end,
        state,
        outcome,
        model,
        step,
        gen,
    ) in data:
        assert c not in ids
        ids.add(c)
        if mode == "blocked":
            assert dev != "WTG_SIM10"
        if phase == "end":
            continue
        stats[phase, state] += 1
        start, end = [round(datetime.fromisoformat(x).timestamp() * 1e9) for x in (start, end)]
        port = "15321" if dev.endswith("01") else str(15400 + int(dev[-2:]))
        reg = "011000050002" if "reactive" in axis else "011000010002"
        hits = [
            k
            for k, (t, raw) in frames.items()
            if k[-1]
            and k[2] == port
            and k[4] == reg
            and start <= t <= end
            and raw == struct.pack(">f", float(v)).hex()
        ]
        if outcome == "NOT_SENT":
            assert not hits
        if state == "SUCCEEDED":
            assert outcome == "CONFIRMED_SUCCESS" and model == "APPLIED" and int(step) > 0 and gen
            assert len(hits) == 1 and hits[0] not in matched
            k = hits[0]
            assert frames[k][0] <= frames[(*k[:-1], False)][0] <= end
            matched.add(k)
    print(mode, stats, "matched", len(matched))
for mode in ["normal", "kill", "recover"]:
    d = root / mode
    targets = defaultdict(list)
    for b, _dev, level, _p, _off, h, _rid, _t in rows(d / "kafka.tsv.gz"):
        targets[b, level].append(h)
    ack = {(s, level): (int(a), int(k)) for s, level, a, k in rows(d / "ack.tsv.gz")}
    n = len(ack)
    for b, s, _dev, _t, _phase, _points, level, hits in rows(d / "records.tsv.gz"):
        assert ack.pop((s, level))[1] == int(hits) == len(targets[b, level])
    assert not ack
    c = Counter()
    for b, _dev, level, status, h, hits in rows(d / "snapshot.tsv.gz"):
        assert len(targets[b, level]) == int(hits)
        c[status, targets[b, level].count(h)] += 1
    print(mode, n, c)
for mode in ["iec104", "patched104"]:
    a = [s.split() for s in (root / (mode + ".tsv")).read_text().splitlines()]
    # 同方向、同 TCP 序号、同载荷的重传保留在原表。
    unique = {}
    for packet in a:
        key = tuple(packet[1:5])
        assert unique.setdefault(key, packet)[5] == packet[5]
    print(mode, "captures", len(a), "unique", len(unique))
    a = list(unique.values())
    assert [r[-1][16:18] for r in a] == ["06", "07", "06", "07", "0a"]
    assert [r[-1][-2:] for r in a] == ["80", "80", "00", "00", "00"]
    assert len({r[-1][20:-2] for r in a}) == 1
    print(mode, "execute to term ns", int(a[-1][0]) - int(a[2][0]))
ledger = defaultdict(list)
for code, _g, n, s, _t in rows(root / "attempts.tsv"):
    ledger[code, n].append(s)
for c, n, x, y, a, b in rows(root / "nodes.tsv"):
    v = ledger.pop((c, n))
    assert (v[0], v[-1], len(v), v.count("FAIL")) == (x, y, int(a), int(b))
assert not ledger
