"""让真实 Broker 的已完成应答迟到至上层观察截止后，再读取原 Future。"""

import asyncio, time, aiokafka, sys
from types import SimpleNamespace
from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime
from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput


async def main():
    mode = sys.argv[1]
    topic = "case270"
    o = KafkaOutput(servers=["kafka:9092"], topic=topic, timeout_ms=200)
    await o.open()
    initial = await o.topic_identity()
    old = o._await_confirmation
    got = asyncio.Event()
    release = asyncio.Event()
    futures = []

    async def hold(f, p):
        futures.append(f)
        if mode == "reply":
            await asyncio.shield(f)
            got.set()
            await release.wait()
        return await old(f, p)

    o._await_confirmation = hold
    ident = o.topic_identity
    calls = 0

    async def epoch():
        nonlocal calls
        calls += 1
        if calls > 1 and mode == "post":
            got.set()
            await release.wait()
        return await ident()

    o.topic_identity = epoch

    async def run():
        result = await o.write_encoded_batch((mode.encode(),), key=mode.encode(), stripe=0)
        runtime = SimpleNamespace(
            output_quota=None, _submitted=True, _adapter=o, _target_epoch=initial
        )
        await CurrentReliableDeliveryRuntime._verify_target(runtime)
        return result

    task = asyncio.create_task(run())
    await asyncio.wait_for(got.wait(), 5)
    o.freeze_submissions(time.monotonic())
    await asyncio.sleep(0.5)
    assert not task.done() and len(futures) == 1 and futures[0].done()
    c = aiokafka.AIOKafkaConsumer(bootstrap_servers="kafka:9092", enable_auto_commit=False)
    await c.start()
    tp = aiokafka.TopicPartition(topic, 0)
    c.assign([tp])
    await c.seek_to_beginning(tp)
    end = (await c.end_offsets([tp]))[tp]
    seen = []
    while await c.position(tp) < end:
        r = await asyncio.wait_for(c.getone(), 5)
        if r.key == mode.encode():
            seen.append(r.offset)
    await c.stop()
    print(
        mode,
        "cold before release",
        seen,
        "original",
        futures[0].result().offset,
        "settled",
        task.done(),
        flush=True,
    )
    assert seen == [futures[0].result().offset]
    release.set()
    out = await asyncio.wait_for(asyncio.shield(task), 5)
    print("delivered", out.delivered, "attempts", len(futures))
    assert out.delivered == (0,) and len(futures) == 1
    await o.close()


asyncio.run(main())
