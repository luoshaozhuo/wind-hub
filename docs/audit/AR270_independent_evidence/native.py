"""独立 Kafka 及 JetStream 隔离项目，按容器暂停点观察原始 Future 和物理偏移。"""

import asyncio, time, sys
import aiokafka, nats
from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput


async def main():
    mode = sys.argv[1]
    topic = "case270"
    nc = await nats.connect("nats://nats:4222")
    js = nc.jetstream()
    name = "CHECK" + mode.upper()
    await js.add_stream(name=name, subjects=[name])
    await js.publish(name, mode.encode())
    sub = await js.pull_subscribe(name, durable="observer")
    (msg,) = await sub.fetch(1, timeout=3)
    assert msg.data == mode.encode()
    out = KafkaOutput(
        servers=["kafka:9092"],
        topic=topic,
        timeout_ms=500,
        linger_ms=5,
        max_batch_size=500 if mode == "joint" else 200,
    )
    await out.open()
    await out.topic_identity()
    producer = out._producer
    orig = producer.send_batch
    pending = []

    async def send(*args, **kw):
        if mode in ("joint", "split") and not pending:
            print("PAUSE", flush=True)
            await asyncio.sleep(0.8)
        fut = await orig(*args, **kw)
        pending.append(fut)
        if mode == "prefix" and len(pending) == 1:
            print("first", (await asyncio.shield(fut)).offset, flush=True)
            out.freeze_submissions(time.monotonic())
        return fut

    producer.send_batch = send
    payload = tuple((mode + str(i)).encode().ljust(105, b"_") for i in range(2))
    if mode == "before":
        print("PAUSE", flush=True)
        await asyncio.sleep(0.8)
        out.freeze_submissions(time.monotonic() + 0.5)
    task = asyncio.create_task(out.write_encoded_batch(payload, key=mode.encode(), stripe=0))
    if mode in ("joint", "split"):
        await asyncio.sleep(1.4)
        print("pending", len(pending), task.done(), flush=True)
        assert pending and not task.done()
        out.freeze_submissions(time.monotonic())
    result = await asyncio.wait_for(asyncio.shield(task), 20)
    print(
        mode,
        "delivered",
        result.delivered,
        "native",
        len(pending),
        "done",
        [f.done() for f in pending],
        result.error,
        flush=True,
    )
    assert result.delivered == {"before": (), "prefix": (0,), "joint": (0, 1), "split": (0,)}[mode]
    if len(result.delivered) == 2:
        await msg.ack_sync()
    info = await sub.consumer_info()
    print("unacked", info.num_ack_pending, flush=True)
    await nc.close()
    await out.close()
    c = aiokafka.AIOKafkaConsumer(bootstrap_servers="kafka:9092", enable_auto_commit=False)
    await c.start()
    tp = aiokafka.TopicPartition(topic, 0)
    c.assign([tp])
    await c.seek_to_beginning(tp)
    end = (await c.end_offsets([tp]))[tp]
    actual = []
    while await c.position(tp) < end:
        r = await asyncio.wait_for(c.getone(), 5)
        if r.key == mode.encode():
            actual.append(r.value)
    await c.stop()
    print(mode, "cold", len(actual), flush=True)
    assert actual == [payload[i] for i in result.delivered]


asyncio.run(main())
