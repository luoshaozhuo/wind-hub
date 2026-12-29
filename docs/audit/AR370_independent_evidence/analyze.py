"""从只读时间记录提取分段实测和正式窗资源指标。"""

import collections
import json
import math
import sys
from pathlib import Path

root = Path(__file__).parent


def lines(path):
    with path.open() as stream:
        yield from stream


def quant(x):
    if not x:
        return []
    y = sorted(x)
    return [len(y)] + [
        round(y[math.ceil(q * len(y)) - 1] / 1e6, 4) for q in (0.5, 0.9, 0.95, 0.99, 0.999, 1)
    ]


def data(d, b):
    end = b + 60_000_000_000
    cp = (d / "cpu").read_text().splitlines()
    assert cp[0] == "100000 100000"
    cpu = [list(map(int, x.split())) for x in cp[1:] if b <= int(x.split()[0]) < end]
    diff = [j - i for i, j in zip(cpu[0], cpu[-1], strict=False)]
    s = collections.defaultdict(list)
    c = collections.Counter()
    cb = {}
    decode = {}
    gc = {}
    quota = {}
    req = {}
    locked = {}
    sent = {}
    wait = {}
    last = {}
    pending = set()
    start = 0
    for entry in lines(d / "sink.clock"):
        t, p, n, *x = entry.split()
        t = int(t)
        win = b <= t < end

        def add(k, a, win=win):
            if win:
                s[k].append(a)

        if n == "loop":
            add("loop", int(x[0]))
        if n == "gc":
            if x[0] == "start":
                gc[p, x[1]] = t
            elif (p, x[1]) in gc:
                add("gc" + x[1], t - gc[p, x[1]])
        if n == "decoded":
            decode[x[0]] = t, int(x[1])
        if n == "_on_message":
            _, a, k, r, drop, q = x
            cb[k] = int(a), t
            if win:
                c["callbacks"] += 1
                c["nats_max"] = max(c["nats_max"], int(q))
                if k in decode:
                    z, num = decode[k]
                    add("decode", z - int(a))
                    add("route_yield", t - z)
                    c["points"] += num
                c["routed"] += int(r) - last.get("r", 0)
                c["drop_delta"] += int(drop) - last.get("d", 0)
                add("callback", t - int(a))
            last.update(r=int(r), d=int(drop))
        if n == "request":
            key = tuple(x)
            req[key] = t
            pending.add(key)
            if win:
                c["max_waiters"] = max(c["max_waiters"], len(pending))
        if n == "got":
            key = tuple(x)
            locked[key] = t
            pending.discard(key)
            add("lock", t - req[key])
        if n == "_write_locked" and x[0] == "start":
            if len(x) == 7:
                add("select", t - locked[tuple(x[4:6])])
            wait[x[2]] = t
        if n == "ask":
            quota[p, *x] = t
        if n == "quota" and (p, *x) in quota:
            add("quota_" + x[0], t - quota[p, *x])
        if n == "write_batch" and x[0] == "start":
            start = t
            if x[2] in wait:
                add("selected_adapter", t - wait[x[2]])
            for k in x[-1].split(","):
                if k in cb:
                    add("callback_adapter", t - cb[k][1])
                sent[k] = [start]
            if win:
                c["batch_max"] = max(c["batch_max"], int(x[1]))
        if n == "write_batch" and x[0] == "end":
            write = int(x[4])
            add("adapter", t - start)
            if write:
                add("pre_socket", write - start)
                add("socket_return", t - write)
            if win:
                c["batches"] += 1
                c["batch_points"] += int(x[1])
                for k, z in zip(
                    ["cas1", "cas0", "cas2", "conflict", "error", "unknown"], x[5:], strict=False
                ):
                    c[k] += int(z)
        if n == "reply" and start:
            add("adapter_reply", t - start)
        if n == "settle" and win:
            c["settle_error"] += int(x[-1])
    return {"cpu": diff, "counts": dict(c), "ms": {k: quant(v) for k, v in sorted(s.items())}}


def history(d):
    for m in ("cold1", "cold2", "healthy1"):
        f = lines(d / (m + ".out"))
        _, b, n, reads = next(f).split()
        out = data(d, int(b))
        ages = []
        lag = []
        nil = 0
        ret = []
        for entry in f:
            due, a, z, *v = map(int, entry.split())
            lag.append(a - due)
            ages.extend(a - i * 1000 for i in v if i)
            ret.extend(z - i * 1000 for i in v if i)
            nil += v.count(0)
        out.update(
            frames=int(n),
            nil=nil,
            keys=nil + len(ret),
            reads=len(lag),
            request=quant(ages),
            returned=quant(ret),
            lag=quant(lag),
            ge=[sum(y >= i * 1000000 for y in ret) for i in range(100, 501, 100)],
        )
        print(d.name, m, json.dumps(out))


if __name__ == "__main__":
    for m in sys.argv[1:]:
        d = root / m
        if m.startswith("hist"):
            history(d)
        else:
            out = data(d, int((d / "BEGIN").read_text()))
            (root / "pub" / m / "path370.json").write_text(json.dumps(out, indent=2))
            print(m, out)
