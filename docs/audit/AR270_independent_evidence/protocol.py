"""保留原始方向、端口、事务号、TCP 序号与时间，分开统计非完整报文。"""

from pathlib import Path
from collections import Counter
import gzip, csv, json, sys, struct

d, out = map(Path, sys.argv[1:])
stats = Counter()
seen = set()
with gzip.open(out / "protocol.tsv.gz", "wt") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    for file in sorted(d.parent.glob(d.name + ".gateway-*.frames")):
        for line in file.open():
            if line.startswith("ready"):
                continue
            t, ips, a, b, seq, raw = line.split()
            a, b = int(a), int(b)
            src = a in {
                1502,
                1503,
                1504,
                1505,
                1506,
                15402,
                15403,
                15701,
                15702,
                15703,
                15704,
                *range(15020, 15024),
                *range(15321, 15326),
            }
            port = a if src else b
            p = bytes.fromhex(raw)
            tid = addr = ""
            fn = "fragment"
            if port in (15701, 15702, 15703):
                fn = "iec104"
            elif len(p) >= 8:
                tx, pid, size, unit, code = struct.unpack(">HHHBB", p[:8])
                if pid == 0 and size + 6 == len(p):
                    tid, fn = tx, str(code)
                    if len(p) >= 10 and not src:
                        addr = int.from_bytes(p[8:10], "big")
            direction = "response" if src else "request"
            stats[f"{port}.{direction}.{fn}"] += 1
            k = (ips, a, b, seq, raw)
            stats["same_tcp_payload"] += k in seen
            seen.add(k)
            w.writerow([t, ips, a, b, seq, tid, fn, addr, raw])
(out / "protocol.json").write_text(json.dumps(stats, indent=2))
