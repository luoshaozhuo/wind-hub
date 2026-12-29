"""由每场脱敏压缩包重算 CPU、业务确认、队列和 Redis 命令计时表。"""

import gzip
import json
import re
import tarfile
from pathlib import Path

root = Path(__file__).parent
print(
    "run callbacks routed cache_drop batch_points cas1 cas0 cas2 conflict error "
    "unknown usage_us user_s sys_s periods throttled throttle_s frames kafka "
    "ack ok pending flight backlog_peak failed dlq samples skip late failed_pub drop_pub "
    "peak_queue eval_n eval_us mget_n mget_us".replace(" ", "\t")
)


def summarize(t):
    def raw(k):
        return t.extractfile(k).read()

    def obj(k):
        return json.loads(raw(k))

    path = obj("path370.json")
    rel = obj("reliable.json")
    col = obj("collector.json")
    dev = list(col["devices"].values())
    health = [
        json.loads(line.split(" ", 1)[1])
        for line in gzip.decompress(raw("metrics.gz")).decode().splitlines()
        if int(raw("BEGIN")) <= int(line.split()[0]) < int(raw("END"))
    ]

    def maximum(suffix):
        return int(max(sum(v for k, v in r.items() if k.endswith("." + suffix)) for r in health))

    def pick(d, keys):
        return [d.get(k, 0) for k in keys.split()]

    def server(command):
        first, last = re.findall(
            "cmdstat_" + command + r":calls=(\d+),usec=(\d+)", raw("redis.window").decode()
        )
        calls = int(last[0]) - int(first[0])
        return [calls, round((int(last[1]) - int(first[1])) / calls, 3)]

    cpu = path["cpu"]
    print(
        Path(t.name).name.split(".")[0],
        *pick(
            path["counts"],
            "callbacks routed drop_delta batch_points cas1 cas0 cas2 conflict error unknown",
        ),
        cpu[1],
        cpu[2] / 1e6,
        cpu[3] / 1e6,
        cpu[4],
        cpu[5],
        cpu[6] / 1e6,
        *pick(rel, "frames records acks ok pending flight"),
        maximum("backlog_messages"),
        maximum("failed_total"),
        maximum("dead_letter_total"),
        *[sum(x[k] for x in dev) for k in ("samples", "skip", "late")],
        *pick(col["counts"], "failed dropped qmax"),
        *server("eval"),
        *server("mget"),
        sep="\t",
    )


for p in sorted(root.glob("*.tar.gz")):
    with tarfile.open(p) as t:
        summarize(t)
