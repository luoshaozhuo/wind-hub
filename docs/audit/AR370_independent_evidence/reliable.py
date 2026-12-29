"""逐源序号和数据等级核对确认日志、Kafka 位置摘要与 JetStream 消费者。"""

import collections
import gzip
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

root = Path(__file__).parent


def lines(path):
    with path.open() as stream:
        yield from stream


def verify(d, o):
    db = sqlite3.connect(
        next(d.glob("ar370*.db")).resolve().as_uri() + "?mode=ro&immutable=1", uri=True
    )
    assert db.execute("select distinct max_staleness_ms from serv_collector").fetchall() == [(500,)]
    routes = {
        (t, entry): "wh_" + hashlib.sha256(i.encode()).hexdigest()[:36]
        for i, t, entry in db.execute(
            "select id,collector_task_id,data_level from task_delivery "
            "where enabled=1 and retired=0 and delivery_mode='reliable'"
        )
    }
    assert len(routes) == 16
    streams = {
        a[0]: tuple(map(int, a[2:]))
        for entry in lines(d / "finaljs")
        if len(a := entry.split()) == 5 and a[1] == "explicit"
    }
    src = {}
    kafka = collections.defaultdict(list)
    ack = collections.defaultdict(list)
    broker = {}
    for line in lines(d / "grab"):
        if line.startswith("J "):
            _, i, b, k, h = line.split()
            src[i] = b, k.split(".")[-2]
        if line.startswith("K "):
            _, topic, p, loc, h, dev, level, b, *_ = line.split()
            kafka[b, level].append((p, loc, h))
    for line in lines(d / "sink.log"):
        if ma := re.search(
            r"AckSent stream=WH_HISTORY seq=(\d+) consumer=(\w+) attempt=(\d+)", line
        ):
            ack[ma[1], ma[2]].append(line.split()[0])
        if mb := re.search(
            r"Kafka confirmed topic=windhub-history partition=(\d+) base_offset=(\d+)", line
        ):
            for j, h in enumerate(line.strip().split("sha256=")[-1].split(",")):
                broker[mb[1], str(int(mb[2]) + j), h] = line.split()[0]
    c = collections.Counter(
        frames=len(src),
        records=sum(map(len, kafka.values())),
        acks=sum(map(len, ack.values())),
        confirmed=len(broker),
    )
    with gzip.open(o / "reliable.tsv.gz", "wt") as f:
        for seq, (b, task) in src.items():
            for level in ["business", "protocol"]:
                name = routes[task, level]
                pending, flight, floor = streams[name]
                loc = kafka[b, level]
                a = ack[seq, name]
                k = [broker.get(x, "") for x in loc]
                ok = len(loc) == len(a) == 1 and k[0] and k[0] <= a[0] and floor >= int(seq)
                c["ok" if ok else "issue"] += 1
                print(
                    seq,
                    level,
                    name,
                    len(loc),
                    len(a),
                    ",".join(k),
                    ",".join(a),
                    floor,
                    sep="\t",
                    file=f,
                )
    c["pending"] = sum(streams[n][0] for n in routes.values())
    c["flight"] = sum(streams[n][1] for n in routes.values())
    (o / "reliable.json").write_text(json.dumps(c, indent=2))
    print(d.name, c)


for m in sys.argv[1:]:
    verify(root / m, root / "pub" / m)
