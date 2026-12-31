"""按采集路由、源微秒与协议点序独立核对容量窗口。"""

from __future__ import annotations

import asyncio
import json
import os
import re
from pathlib import Path
from typing import Any

import nats

from contracts import acquisition_frame as frame
from contracts.ordered_values import micros
from tests.e2e.test_three_exit import _binary, _tdengine_rows
from tests.support.functional_capture import read_layouts

# 每字节四点，GOOD 的两位编码为 01。
_GOOD = bytes(sum(((b >> shift) & 3) == 1 for shift in (0, 2, 4, 6)) for b in range(256))


async def watermark(config: dict[str, Any]) -> int:
    client = await nats.connect(os.environ[config["url_env"]], allow_reconnect=False)
    try:
        return (await client.jetstream().stream_info(config["stream"])).state.last_seq
    finally:
        await client.close()


async def source_batches(
    config: dict[str, Any], layouts: dict[str, frame.Layout], after: int, left: int, right: int
) -> dict[tuple[str, int], bytes]:
    """只读 JetStream，不加入业务消费组。缺页、身份冲突和源缺失均不准放行。"""
    client = await nats.connect(os.environ[config["url_env"]], allow_reconnect=False)
    batches: dict[tuple[str, int], bytes] = {}
    try:
        js = client.jetstream()
        stream = config["stream"]
        state = (await js.stream_info(stream)).state
        assert state.first_seq <= after + 1 and state.last_seq > after, "源流缺页或重置"
        for start in range(after + 1, state.last_seq + 1, 32):
            ids = range(start, min(start + 32, state.last_seq + 1))
            messages = await asyncio.gather(*(js.get_msg(stream, seq=i) for i in ids))
            for i, msg in zip(ids, messages, strict=True):
                assert msg.seq == i and msg.subject and msg.data
                if msg.subject not in layouts:
                    continue
                batch = frame.decode(
                    msg.subject,
                    msg.data,
                    layouts[msg.subject],
                    mode="reliable",
                    max_samples=500,
                    max_bytes=16777216,
                )
                assert msg.headers and msg.headers.get("Nats-Msg-Id") == batch.batch_id
                at = micros(batch.sample_time)
                if left <= at < right:
                    key = (batch.device_id, at)
                    assert len(batch.samples) == 500
                    good = bytes(s.quality == "good" and s.value is not None for s in batch.samples)
                    assert batches.setdefault(key, good) == good, "源批次冲突"
    finally:
        await client.close()
    return batches


def reconcile(
    device: str,
    source: dict[int, bytes],
    rows: list[list[Any]],
    expected: int,
    left: int,
    right: int,
) -> dict[str, int]:
    """同一设备同一时标只计一次，超额采集不抵销其他设备的缺口。"""
    persisted: dict[int, bytes] = {}
    for name, stamp, bitmap in rows:
        assert name == device and isinstance(stamp, int) and left <= stamp < right
        quality = _binary(bitmap)
        assert len(quality) == 125
        assert persisted.setdefault(stamp, quality) == quality, "落库批次冲突"
    matched = 0
    for at, good in source.items():
        if at not in persisted:
            continue
        bits = persisted[at]
        if all(good):
            matched += sum(bits.translate(_GOOD))
        else:
            matched += sum(
                ok and (bits[i // 4] >> (2 * (i % 4))) & 3 == 1 for i, ok in enumerate(good)
            )
    return {
        "source_points": len(source) * 500,
        "matched_points": matched,
        "credited_points": min(expected, matched),
        "extra_batches": len(persisted.keys() - source.keys()),
    }


def coverage(
    config: dict[str, Any],
    devices: list[str],
    after: int,
    left: int,
    right: int,
    seconds: int,
    evidence: Path,
) -> dict[str, int]:
    binding = config["capacity_binding"]
    table = binding["table"]
    assert re.fullmatch(r"[A-Za-z0-9_]+\.[A-Za-z0-9_]+", table)
    layouts = read_layouts(Path(binding["database"]))
    routes = {route: layout for route, layout in layouts.items() if route.split(".")[-1] in devices}
    assert len(routes) == len(devices) and {k.split(".")[-1] for k in routes} == set(devices)
    assert all(list(layout.names) == binding["columns"] for layout in routes.values())
    batches = asyncio.run(source_batches(config["nats"], routes, after, left, right))
    per_device: dict[str, dict[str, int]] = {}
    expected = 500 * 10 * seconds
    with evidence.open("w", encoding="utf-8") as output:
        for device in devices:
            assert re.fullmatch(r"[A-Za-z0-9_-]+", device)
            sql = (
                f"SELECT device_id,CAST(ts AS BIGINT),quality FROM {table} "
                f"WHERE device_id='{device}' AND ts>={left} AND ts<{right} ORDER BY ts"
            )
            rows = _tdengine_rows(dict(config["tdengine"], sql=sql))
            source = {at: good for (name, at), good in batches.items() if name == device}
            report = reconcile(device, source, rows, expected, left, right)
            per_device[device] = report
            output.write(
                json.dumps(
                    {
                        "device": device,
                        "sql": sql,
                        "source": {k: v.hex() for k, v in source.items()},
                        "rows": rows,
                        "report": report,
                    }
                )
                + "\n"
            )
    return {
        key: sum(item[key] for item in per_device.values())
        for key in ("source_points", "matched_points", "credited_points", "extra_batches")
    }
