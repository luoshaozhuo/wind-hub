"""核对命令边界、逐点回读、各槽质量及 EE 三个截面，保留所有非成功状态。"""

import csv, struct, gzip
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

p = Path(__file__).parent


def stamp(s):
    return round(datetime.fromisoformat(s).timestamp() * 1e6)


def rows(f):
    if not f.exists():
        return []
    with gzip.open(f, "rt") if f.suffix == ".gz" else f.open() as h:
        return list(csv.reader(h, delimiter="\t"))


print(
    "场次 预热 主窗 窗后 写对 成功 执行 回读 末态落账 最长受理到发ms 最长受理到应ms 过期发 槽 唯一槽 未采槽 非全好槽 主窗迟到 发布距槽起至少100ms 全值向量 在线 初算 再算 同摘要"
)
for path in sorted(p.glob("*/dispatch.tsv")):
    o = path.parent

    def data(n):
        return rows(o / (n + ".tsv"))

    events = defaultdict(dict)
    for cid, seq, kind, state, at, dis, io, pub, recv in rows(path):
        assert kind not in events[cid]
        events[cid][kind] = (state, at, dis, io, pub)
    cmd = data("commands")
    pair = {x[0]: x for x in data("paired")}
    matches = {x[0]: x for x in data("match")}
    assert len(set(x[2] for x in cmd)) == len(cmd) == len(matches)
    assert len(pair) == len(data("paired"))
    count = Counter()
    times = []
    ids = set()
    for phase, req, cid, dev, axis, val, t, u, state, ack, model, step, g in cmd:
        count[phase] += 1
        m = matches[cid]
        if m[1] == "1":
            assert m[2] not in ids
            ids.add(m[2])
        if cid in pair:
            s, e = map(int, pair[cid][-2:])
            times.append((s // 1000 - stamp(t), e // 1000 - stamp(t)))
            count["expired"] += s // 1000 >= stamp(m[4])
        count["ok"] += state == "SUCCEEDED"
        count["dg"] += model == "APPLIED"
        count["same"] += m[6] != "None" and struct.pack(">f", float(m[6])) == struct.pack(
            ">f", float(val)
        )
        count["db"] += (
            "ACCEPTED" in events[cid] and events[cid].get("COMPLETED", [None])[0] == state
        )
    a, b = [int((o / k).read_text()) for k in ("BEGIN", "END")]
    q = data("quality")
    unique = {(x[1], x[2]) for x in q}
    late = [x for x in data("late") if a <= int(x[1]) < b]
    ee = defaultdict(set)
    for x in data("ee"):
        if len(x) > 7:
            ee[x[0]].add(tuple(x[1:]))
    print(
        o.name,
        count["warmup"],
        count["main"],
        count["end"],
        len(pair),
        count["ok"],
        count["dg"],
        count["same"],
        count["db"],
        *[max(col) / 1000 for col in zip(*times)],
        count["expired"],
        len(q),
        len(unique),
        sum(x[4] == "n" * 75 for x in q),
        sum(x[4] != "g" * 75 for x in q),
        len(late),
        sum(int(x[6]) >= 100000 for x in rows(o / "rounds.tsv.gz")),
        sum(x[6] == "75" for x in rows(o / "values.tsv.gz")),
        len(ee["list"]),
        len(ee["trial"]),
        len(ee["again"]),
        len(ee["list"] & ee["trial"] & ee["again"]),
    )
