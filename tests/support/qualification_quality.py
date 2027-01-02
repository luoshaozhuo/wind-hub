"""仅在隔离设备网为仿真机组建立 IEC104 总召品质试验，不产生控制报文。"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

from hat.drivers import iec104, net
from hat.drivers.iec101 import common as iec101

FIELD = os.environ.get("FIELD_PREFIX", "192.168.40")
MODE = Path("/tmp/qualification-mode")


def measurement(message: Any, mode: str) -> Any:
    """保留 G2 实测数值和地址，只对指定模拟测点施加协议品质条件。"""
    if (
        not isinstance(message, iec101.DataMsg)
        or message.asdu_address != 1
        or message.io_address != 1001
        or not isinstance(message.data, iec101.FloatingData)
    ):
        return message
    if mode == "NOT_COLLECTED":
        return None
    if mode not in ("BAD", "UNCERTAIN"):
        return message
    q = message.data.quality._replace(invalid=mode == "BAD", not_topical=mode == "UNCERTAIN")
    return message._replace(data=message.data._replace(quality=q))


async def session(client: iec104.Connection) -> None:
    try:
        # 只在首次总召转发前容忍 G2 监听启动竞态，已转发的请求禁止重发。
        addr = net.TcpAddress(FIELD + ".10", 2404)
        async with asyncio.timeout(2):
            while client.is_open:
                try:
                    source = await iec104.connect(addr)
                    break
                except ConnectionRefusedError:
                    await asyncio.sleep(0.1)
            else:
                return
        try:
            while client.is_open:
                for request in await client.receive():
                    if not isinstance(request, iec101.InterrogationMsg) or request.request != 20:
                        return
                    mode = MODE.read_text().strip() if MODE.exists() else ""
                    await source.send([request])
                    async with asyncio.timeout(5):
                        while True:
                            batch = await source.receive()
                            # 缺测只移除指定遥测点，保留其余数据及总召结束帧。
                            forwarded = [
                                row for msg in batch if (row := measurement(msg, mode)) is not None
                            ]
                            if forwarded:
                                await client.send(forwarded)
                            if any(
                                isinstance(msg, iec101.InterrogationMsg)
                                and msg.cause == iec101.CommandResCause.ACTIVATION_TERMINATION
                                for msg in batch
                            ):
                                break
        finally:
            await source.async_close()
    finally:
        await client.async_close()


async def main() -> None:
    server = await iec104.listen(session, addr=net.TcpAddress(FIELD + ".11", 2404))
    await server.wait_closed()


if __name__ == "__main__":
    asyncio.run(main())
