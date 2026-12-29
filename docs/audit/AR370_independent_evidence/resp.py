"""用真实 StreamReader 验证分段、连续及非法 RESP2 数组。"""

import asyncio

from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisOutput


async def main():
    out = RedisOutput(host="localhost", port=1, namespace="audit", timeout_ms=100)
    for values in ([1] * 500, [-1, 1, 2, 0] * 125, [-1] * 500, [2, 0, 1, -1], [-1, 1]):
        chunk = f"*{len(values)}\r\n".encode() + b"".join(f":{x}\r\n".encode() for x in values)
        for i in range(len(chunk) + 1):
            r = out._reader = asyncio.StreamReader()
            r.feed_data(chunk[:i])
            asyncio.get_running_loop().call_soon(r.feed_data, chunk[i:] + b"*1\r\n:0\r\n")
            assert await out._integer_array(len(values)) == values
            assert await out._integer_array(1) == [0]
        print(len(values), values[0], len(chunk) + 1)
    for bad in (
        b"*2\r\n:1\r\n",
        b"*1\r\n:1\r",
        b"*1\r\n:9\r\n",
        b"*1\r\n:-2\r\n",
        b"-ERR\r\n",
        b"*-1\r\n",
        b"*1\r\n+1\r\n",
        b"*1\r\n:01\r\n",
    ):
        r = out._reader = asyncio.StreamReader()
        r.feed_data(bad)
        r.feed_eof()
        try:
            await out._integer_array(1)
        except ConnectionError:
            continue
        raise AssertionError(bad)
    print("8 malformed responses rejected")


asyncio.run(main())
