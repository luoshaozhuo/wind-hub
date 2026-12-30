"""通过真实 TCP 对端向生产采集监督器注入 FC04 故障。"""

import asyncio
import struct
import time
from dataclasses import replace

from tests.collector.configuration.test_collector_hot_reload_real_protocol import (
    AcquisitionPlan,
    CollectorAcquisition,
    ConnectionEndpoint,
    Device,
    DeviceId,
    DevicePlan,
    ModbusDriver,
    RecordingPublisher,
    _point,
    _table,
)


async def run(mode):
    start = time.monotonic()

    def t():
        return round(time.monotonic() - start, 5)

    opened = []
    closed = []
    reads = []
    samples = []
    failed = asyncio.Event()

    async def serve(r, w):
        n = len(opened)
        opened.append(t())
        try:
            while True:
                header = await r.readexactly(7)
                body = await r.readexactly(int.from_bytes(header[4:6], "big") - 1)
                assert body == bytes.fromhex("0400640002"), body
                bad = len(reads) == 3 or (mode != "once" and len(reads) > 3 and t() < 6)
                reads.append((t(), n, bad))
                reply = b"\x84\x04" if bad else struct.pack(">BBf", 4, 4, 123.0)
                w.write(header[:4] + struct.pack(">H", len(reply) + 1) + header[6:] + reply)
                await w.drain()
                if bad:
                    failed.set()
        except asyncio.IncompleteReadError:
            pass
        finally:
            closed.append((n, t()))
            w.close()
            await w.wait_closed()

    class Record(RecordingPublisher):
        async def publish(self, device_id, values, **kwargs):
            samples.append((t(), values[0].quality.value, values[0].value))

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    point = _point("speed", 100)
    table = _table(
        replace(point, ext={**point.ext, "register_type": "input"}), table_id="pt_old_table"
    )
    device = Device(
        device_id=DeviceId("device_farm-a_1"),
        device_model_id="model_component",
        endpoint=ConnectionEndpoint(host="127.0.0.1", port=server.sockets[0].getsockname()[1]),
        device_group_ids=("group_farm-a",),
    )
    plan = DevicePlan(
        device,
        table,
        0.1,
        "START",
        "poll",
        device_type="device_type_component",
        point_table_id=table.point_table_id,
        task_id="task-component",
        device_config_id="device_farm-a.0.0",
    )
    acq = CollectorAcquisition(
        lambda d, t: ModbusDriver(d.endpoint, t, {"word_order": "big_endian", "timeout": 2.0}),
        Record(),
    )
    async with server:
        await acq.start(AcquisitionPlan("site", (plan,), 2.0, 2.0, 5.0), revision="r1")
        worker = next(iter(acq.workers.values()))
        try:
            async with asyncio.timeout(14):
                await failed.wait()
                if mode != "stop":
                    while not any(x[1] == "bad" for x in samples) or samples[-1][1] != "good":
                        await asyncio.sleep(0.01)
                    await asyncio.sleep(0.21)
        finally:
            await acq.stop()
            count = len(opened)
            await asyncio.sleep(5.2 if mode == "stop" else 0.1)
            print(mode, opened, closed, reads, samples, worker.actual_state, flush=True)
            assert (
                count == len(opened) == len(closed)
                and not worker.driver.is_open()
                and worker._poll is None
            )
        if mode == "once":
            assert count == 2 and samples[4][0] - samples[3][0] < 5
        if mode == "persistent":
            assert count >= 3 and opened[2] - opened[1] >= 4.9


for mode in ("once", "persistent", "stop"):
    asyncio.run(run(mode))
