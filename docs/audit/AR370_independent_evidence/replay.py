import asyncio
import base64
import datetime
import json
import struct
import sys
import time
from pathlib import Path

import nats

from contracts import acquisition_frame as f

m = sys.argv[1]
b, rev, rows = json.loads(Path("/data/" + m + ".json").read_text())


async def main():
    c = await nats.connect("nats://nats:4222")
    r, w = await asyncio.open_connection("redis", 6379)
    frames = []
    for entry in Path("/data/" + m + ".frames").read_text().splitlines():
        i, k, h, p = entry.split()
        data = base64.b64decode(p)[16:]
        a, u = struct.unpack_from(">qq", data)
        frames.append((k, a, u, data))
    shift = ((time.time_ns() - frames[0][2] * 1000) // 1000000000 + 2) * 1000000
    print("window", b + shift * 1000, len(frames), len(rows), flush=True)

    async def wait(t):
        await asyncio.sleep(max(0, (t + shift * 1000 - time.time_ns()) / 1e9))

    async def pub():
        for k, a, u, d in frames:
            v = struct.pack(">qq", a + shift, u + shift) + d[16:]
            p = f._seal(k, rev[k], v) + v
            await wait(u * 1000)
            await c.publish(k, p, headers={"Nats-Msg-Id": f.origin(k, a + shift)})
        await c.flush()

    async def read():
        for t, keys in rows:
            await wait(t)
            x = time.time_ns()
            w.write(("MGET " + " ".join(keys) + "\r\n").encode())
            assert await r.readline() == f"*{len(keys)}\r\n".encode()
            vals = []
            for _k in keys:
                n = int((await r.readline())[1:])
                vals.append(await r.readexactly(n + 2) if n >= 0 else None)
            y = time.time_ns()
            print(
                t + shift * 1000,
                x,
                y,
                *[
                    round(
                        datetime.datetime.fromisoformat(json.loads(v)["sample_time"]).timestamp()
                        * 1e6
                    )
                    if v
                    else 0
                    for v in vals
                ],
                flush=True,
            )

    await asyncio.gather(pub(), read())
    await c.close()


asyncio.run(main())
