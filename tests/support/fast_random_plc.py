"""仅供隔离测试网络，由本机独立 Modbus 端口提供每台机组的随机浮点帧。"""

import argparse
import asyncio
import ipaddress
import json
import random
import struct
import time
from collections import Counter

_REQUEST = struct.Struct(">HHHBBHH")
_PERIOD = 100_000_000


def validate(units: int, width: int, host: str) -> None:
    """限制到四个独立工况和明确的本机或私网地址。"""
    address = ipaddress.IPv4Address(host)
    if not (
        address.is_loopback
        or any(
            address in ipaddress.IPv4Network(net)
            for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        )
    ):
        raise ValueError("需要明确的隔离网络地址")
    if (units, width) not in {(66, 500), (100, 500), (200, 500), (200, 30)}:
        raise ValueError("无效的设备与字段组合")


async def run(units: int, width: int, seconds: int, host: str) -> None:
    """预生成整场，首次读起始寄存器锁定本轮快照，每个请求单独回包。"""
    validate(units, width, host)
    if seconds < 1:
        raise ValueError("供数时长必须为正")
    pool = range(65536)
    codec = struct.Struct(f">{width}f")
    banks: dict[int, list[bytes]] = {}
    requests: Counter[int] = Counter()
    cycles: Counter[int] = Counter()
    for port in range(16000, 16000 + units):
        rng = random.Random(port)
        banks[port] = [codec.pack(*rng.choices(pool, k=width)) for _ in range(seconds * 10)]
    errors = 0

    async def client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        nonlocal errors
        port = writer.get_extra_info("sockname")[1]
        frame = None
        try:
            while True:
                raw = await reader.readexactly(12)
                _, proto, size, unit, func, address, count = _REQUEST.unpack(raw)
                offset = 2 * (address - 20000)
                if (
                    (proto, size, unit, func) != (0, 6, 1, 3)
                    or not 1 <= count <= 125
                    or offset < 0
                    or offset + count * 2 > codec.size
                ):
                    errors += 1
                    return
                tick = (time.monotonic_ns() - epoch) // _PERIOD
                if not 0 <= tick < seconds * 10:
                    return
                if offset == 0:
                    frame = banks[port][tick]
                    cycles[port] += 1
                if frame is None:
                    errors += 1
                    return
                writer.write(
                    raw[:4]
                    + bytes((0, 3 + 2 * count, 1, 3, 2 * count))
                    + frame[offset : offset + 2 * count]
                )
                await writer.drain()
                requests[port] += 1
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    servers = []
    try:
        for port in banks:
            servers.append(await asyncio.start_server(client, host, port, start_serving=False))
        epoch = time.monotonic_ns()
        for server in servers:
            await server.start_serving()
        print(
            json.dumps(
                {
                    "ready_utc_ns": time.time_ns(),
                    "units": units,
                    "width": width,
                    "seconds": seconds,
                }
            ),
            flush=True,
        )
        cpu = time.process_time()
        await asyncio.sleep(seconds)
        print(
            json.dumps(
                {
                    "cpu_seconds": time.process_time() - cpu,
                    "requests": requests,
                    "starts": cycles,
                    "invalid": errors,
                }
            ),
            flush=True,
        )
    finally:
        for server in servers:
            server.close()
            await server.wait_closed()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--units", type=int, required=True, choices=(66, 100, 200))
    parser.add_argument("--fields", type=int, required=True, choices=(30, 500))
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--bind", default="127.0.0.1")
    args = parser.parse_args()
    asyncio.run(run(args.units, args.fields, args.seconds, args.bind))
