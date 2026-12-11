"""Stage D: IEC104 real value-chain evidence collection (read-only probes)."""
import asyncio
import base64
import json
import os
import socket
import sys
import urllib.request

sys.path.insert(0, "/home/luosh/wind-hub/src")
sys.path.insert(0, "/home/luosh/wind-hub")

import grpc  # noqa: E402
import nats  # noqa: E402
from contracts import common_pb2 as common  # noqa: E402
from contracts import common_pb2_grpc as common_rpc  # noqa: E402
from contracts.sample_batch import SampleBatch  # noqa: E402

REC = "/tmp/windhub-int-recordings-20261211-fn01"


def tdsql(sql: str):
    req = urllib.request.Request(
        "http://127.0.0.1:16041/rest/sql", data=sql.encode(), method="POST",
        headers={"Authorization": "Basic " + base64.b64encode(b"root:taosdata").decode(),
                 "Content-Type": "text/plain"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read()).get("data") or []


def main() -> None:
    # 1) DG recordings = model output (post-encoding truth)
    import glob
    rows = []
    for f in sorted(glob.glob(f"{REC}/*.jsonl"))[-3:]:
        for line in open(f, encoding="utf-8"):
            if line.strip():
                row = json.loads(line)
                if row.get("device_id") == "WTG_I104_SIM":
                    rows.append(row)
    if rows:
        r = rows[-1]
        print(f"L1_DG_TRUTH n={len(rows)} last: point={r.get('point_id')} value={r.get('value')} quality={r.get('quality')} time={r.get('time')}")
    else:
        print("L1_DG_TRUTH none")

    # 2) NATS JetStream batch = collector received (GI samples)
    async def nats_probe():
        nc = await nats.connect(servers=["nats://127.0.0.1:14222"])
        js = nc.jetstream()
        try:
            msg = await js.get_last_msg("WH_HISTORY", "wh.hist.batch.simulation.collector-reliable.WTG_I104_SIM")
            batch = SampleBatch.decode(msg.data, "reliable", subject=msg.subject)
            for s in batch.samples:
                print(f"L3_COLLECTOR point={s.point_id} value={s.value} quality={s.quality} t={s.sample_time} bid={batch.batch_id[:8]}")
        except Exception as exc:
            print("L3_COLLECTOR", type(exc).__name__)
        await nc.close()
    asyncio.run(nats_probe())

    # 3) Redis realtime readback
    s = socket.create_connection(("127.0.0.1", 16379), timeout=5)
    s.sendall(b"*2\r\n$4\r\nKEYS\r\n$1\r\n*\r\n")
    data = b""
    s.settimeout(2)
    try:
        while True:
            c = s.recv(65536)
            if not c:
                break
            data += c
    except OSError:
        pass
    s.close()
    import re
    keys = [n.decode() for n in re.findall(rb"\$[0-9]+\r\n([^\r\n]+)\r\n", data) if "WTG_I104_SIM" in n.decode()]
    print(f"L4_REDIS keys={keys[:2]}")

    # 4) TDengine SQL readback
    dbs = [r[0] for r in tdsql("SHOW DATABASES")]
    db = next((d for d in dbs if str(d).startswith("wh_simulation")), None)
    if db:
        stables = [r[0] for r in tdsql(f"SHOW {db}.STABLES")]
        total = 0
        for st in stables:
            n = tdsql(f"SELECT COUNT(*) FROM {db}.{st}")
            total += int(n[0][0]) if n else 0
        print(f"L5_TDENGINE db={db} stables={len(stables)} rows={total}")
    else:
        print("L5_TDENGINE no db")


if __name__ == "__main__":
    main()
