"""端点收发按 TCP 序号和事务头关联，保留完整时间跨度与迟到日志。"""

import sys, re, csv
from datetime import datetime
from collections import Counter
from pathlib import Path

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name
slots = {}
with (o / "quality.tsv").open() as f:
    for seq, dev, t, r, q in csv.reader(f, delimiter="\t"):
        slot = round(datetime.fromisoformat(t).timestamp() * 1e9)
        assert (dev, slot) not in slots
        slots[dev, slot] = q
print("quality", Counter((len(q), q.count("g")) for q in slots.values()))


def parse(name):
    pack = {}
    for line in (d / name).open():
        if line.startswith("ready"):
            continue
        t, ip, src, dst, seq, msg = line.split()
        if msg[14:16] not in ("04", "10"):
            continue
        pack.setdefault((ip, src, dst, seq, msg), int(t))
    return pack


peer = parse("frames")
client = parse("client") if (d/"client").exists() else {}
req = {}
late = []
with (o / "late.tsv").open("w") as f:
    for line in (d / "collector.log").open():
        if "Late acquisition device=WTG_SIM" in line:
            fields = dict(re.findall(r"(\w+)=([^ ]+)", line.strip()))
            t = round(datetime.fromisoformat(fields["sampled_at"]).timestamp() * 1e9)
            late.append((fields["device"], t))
            print(
                fields["device"],
                t,
                *[
                    fields.get(x)
                    for x in (
                        "wake_delay_ms",
                        "lock_ms",
                        "setup_ms",
                        "io_ms",
                        "decode_ms",
                        "late_ms",
                        "loop_cpu_ms","gc_ms",
                    )
                ],
                sep="\t",
                file=f,
            )
with (o / "fc04.tsv").open("w") as out:
    for k, v in client.items():
        ip, src, dst, seq, msg = k
        if msg[14:16] != "04":
            continue
        if len(msg) == 24:
            req[dst, src, msg[:4]] = (v, peer.get(k), msg[16:])
        elif (src, dst, msg[:4]) in req:
            port = int(src)
            if port != 15321 and not 15402 <= port <= 15410:
                continue
            dev = "WTG_SIM01" if port == 15321 else "WTG_SIM%02d" % (port - 15400)
            sent, got, register = req.pop((src, dst, msg[:4]))
            if v - sent >= 20_000_000 or any(
                x == dev and t <= sent < t + 200_000_000 for x, t in late
            ):
                print(
                    dev, src, dst, msg[:4], register, sent, got, peer.get(k), v, sep="\t", file=out
                )
print("late", len(late), "in window", sum(k in slots for k in late))
