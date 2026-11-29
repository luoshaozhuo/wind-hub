"""KafkaOutput.write_encoded_batch 进程内单测（fake producer，B2 BatchBuilder 表面）。

旧接口 write_batch 的等价覆盖在 test_kafka_output_partition_cache.py；
本文件钉死 write_encoded_batch 不得退化的契约（R10 B2 后由逐记录 send
迁移到 create_batch/send_batch，fake 表面随之迁移，业务断言一条不放松）：

- 预编码 bytes 原样上线，key/stripe 由调用方显式指定，首条 miss 走
  metadata 等待 + partitioner，同 Key 后续批次全部显式分区短路；
- 分区解析失败 fail-closed：任何 Builder 提交前即返回，无 Future 可孤儿；
- metadata 失效（R7 竞态）不清空在途 Future 的所有权、不抛 KeyError；
- send_batch 失败 fail-closed break，确认拒绝 UNKNOWN 不当成功；未 open 报错；
- 同 stripe 串行；不同分区并行；同分区就绪请求合并并分别结算。

R8 八项守卫的进程内回归保留在本文件与 test_kafka_attempt_counters.py，
二者共享同一套 fake 基建。
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import pytest

from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput, _KafkaWrite
from tests.sink_service.unit.kafka_producer_fake import (
    KEY,
    STRIPE,
    TOPIC,
    _FakeProducer,
    _output,
    _payloads,
    build_producer_env,
)

pytestmark = [pytest.mark.unit, pytest.mark.reliability]


@pytest.fixture
def producer_env(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    return build_producer_env(monkeypatch)


async def test_encoded_bytes_go_on_wire_unchanged_with_explicit_key_and_stripe(
    producer_env: dict[str, Any],
) -> None:
    output = _output()
    await output.open()
    try:
        payloads = _payloads(5)
        outcome = await output.write_encoded_batch(payloads, key=KEY, stripe=STRIPE)
        producer: _FakeProducer = producer_env["producer"]
        assert outcome.error == ""
        assert outcome.delivered == (0, 1, 2, 3, 4)
        assert outcome.kafka_stage_seconds is not None
        assert len(outcome.kafka_stage_seconds) == 4
        assert all(seconds >= 0 for seconds in outcome.kafka_stage_seconds)
        # 首条 miss：一次 metadata 等待 + 一次 partitioner，之后缓存短路。
        assert producer.metadata_waits == 1
        assert producer.partition_calls == 1
        assert len(producer.submissions) == 1
        builder, topic, partition = producer.submissions[0]
        assert topic == TOPIC and partition == 3
        # key 与预编码 bytes 原样透传，生产层不重新序列化。
        assert [record[0] for record in builder.records] == [KEY] * 5
        assert [record[1] for record in builder.records] == list(payloads)
        assert dict(output._partition_cache) == {KEY: 3}  # noqa: SLF001

        # 第二批：缓存全命中，metadata/partitioner 零新增调用。
        outcome2 = await output.write_encoded_batch(_payloads(2), key=KEY, stripe=STRIPE)
        assert outcome2.delivered == (0, 1)
        assert producer.metadata_waits == 1
        assert producer.partition_calls == 1
        assert all(partition == 3 for _builder, _topic, partition in producer.submissions)
    finally:
        await output.close()


async def test_partition_failure_never_orphans_submitted_encoded_futures(
    producer_env: dict[str, Any],
) -> None:
    producer_env["flags"]["partition_fails"] = True
    output = _output()
    await output.open()
    try:
        outcome = await output.write_encoded_batch(_payloads(4), key=KEY, stripe=STRIPE)
        producer: _FakeProducer = producer_env["producer"]
        # B2 语义：分区解析先于任何 Builder 提交，失败即整体 fail-closed，
        # 没有任何已提交 Future——无孤儿的业务断言以「零提交零 Future」钉死。
        assert outcome.delivered == ()
        assert "partition unavailable" in outcome.error
        assert output._partition_cache == {}  # noqa: SLF001
        assert producer.submissions == []
        assert producer.futures == []
    finally:
        await output.close()


async def test_metadata_invalidation_during_encoded_send_does_not_raise_or_orphan(
    producer_env: dict[str, Any],
) -> None:
    """R7 竞态回归：Builder 在途确认期间 metadata listener 清空缓存。

    旧缺陷在缓存命中分支无条件 move_to_end，缓存被清空后 KeyError 使
    已提交 Future 孤儿化并触发 NAK 重投前缀重复。现行实现用
    `elif record_key in cache` 守卫，本用例钉死该行为。
    """
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]
    try:
        # 第一批建立缓存。
        await output.write_encoded_batch(_payloads(1), key=KEY, stripe=STRIPE)
        assert dict(output._partition_cache) == {KEY: 3}  # noqa: SLF001

        def invalidate() -> None:
            producer.client.cluster.fire_metadata_event()
            # 只在第二批提交期间触发一次，随后摘除钩子避免清空重建后的缓存
            producer_env["gates"].pop("on_send_batch", None)

        producer_env["gates"]["on_send_batch"] = invalidate
        outcome = await output.write_encoded_batch(_payloads(3), key=KEY, stripe=STRIPE)

        assert outcome.delivered == (0, 1, 2)
        assert outcome.error == ""
        assert output._partition_cache == {}  # noqa: SLF001
        assert all(future.awaited == 1 for future in producer.futures)
        # 下一批重新走 metadata 等待并重建缓存，全程不抛 KeyError。
        await output.write_encoded_batch(_payloads(1), key=KEY, stripe=STRIPE)
        assert dict(output._partition_cache) == {KEY: 3}  # noqa: SLF001
        assert producer.metadata_waits == 2
    finally:
        await output.close()


async def test_send_failure_fails_closed_and_keeps_cache_empty(
    producer_env: dict[str, Any],
) -> None:
    producer_env["flags"]["send_batch_fails"] = True
    output = _output()
    await output.open()
    try:
        outcome = await output.write_encoded_batch(_payloads(3), key=KEY, stripe=STRIPE)
        producer: _FakeProducer = producer_env["producer"]
        assert outcome.delivered == ()
        assert "not queued" in outcome.error
        assert output._partition_cache == {}  # noqa: SLF001
        # break：首个 Builder 被拒后不再尝试后续提交
        assert producer.send_attempts == 1
        assert producer.submissions == []
    finally:
        await output.close()


async def test_rejected_confirmation_is_not_delivered_but_future_awaited(
    producer_env: dict[str, Any],
) -> None:
    producer_env["flags"]["confirm_fails"] = True
    output = _output()
    await output.open()
    try:
        outcome = await output.write_encoded_batch(_payloads(2), key=KEY, stripe=STRIPE)
        producer: _FakeProducer = producer_env["producer"]
        assert outcome.delivered == ()
        assert "not confirmed" in outcome.error
        assert outcome.kafka_stage_seconds is not None
        assert outcome.kafka_stage_seconds[3] >= 0
        # B2 下两点同属一个 Builder，唯一 Future 仍被 await 到终局
        assert len(producer.futures) == 1
        assert all(future.awaited == 1 for future in producer.futures)
    finally:
        await output.close()


async def test_encoded_write_without_open_returns_error_outcome() -> None:
    output = KafkaOutput(servers=["127.0.0.1:9092"], topic=TOPIC, timeout_ms=10000)
    outcome = await output.write_encoded_batch(_payloads(1), key=KEY, stripe=STRIPE)
    assert outcome.delivered == ()
    assert "not connected" in outcome.error


async def test_same_stripe_serializes_while_distinct_partitions_overlap(
    producer_env: dict[str, Any],
) -> None:
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]
    gate = asyncio.Event()
    producer_env["gates"]["send_gate"] = gate
    other_key = b"farm-a:collector-1:WT002"
    producer_env["gates"]["partitions"] = {other_key: 4}
    try:
        other_stripe = (STRIPE + 1) % 128
        first = asyncio.create_task(
            output.write_encoded_batch(_payloads(1), key=KEY, stripe=STRIPE)
        )
        # 等第一条进入门控 send_batch。
        for _ in range(40):
            await asyncio.sleep(0.005)
            if producer.send_attempts:
                break
        # 同 stripe 必须阻塞在设备锁上，不能进入 send_batch。
        same_stripe = asyncio.create_task(
            output.write_encoded_batch(_payloads(1), key=KEY, stripe=STRIPE)
        )
        other = asyncio.create_task(
            output.write_encoded_batch(_payloads(1), key=other_key, stripe=other_stripe)
        )
        for _ in range(40):
            await asyncio.sleep(0.005)
            if producer.send_attempts == 2:
                break
        # 不同分区并行提交，同 stripe 仍被锁挡住。
        assert producer.send_attempts == 2
        assert len(producer.submissions) == 0
        gate.set()
        results = await asyncio.gather(first, same_stripe, other)
        assert all(result.delivered == (0,) for result in results)
        assert len(producer.submissions) == 3
    finally:
        await output.close()


async def test_same_partition_merges_keys_and_preserves_original_indexes(
    producer_env: dict[str, Any],
) -> None:
    producer_env["capacity"]["value"] = 3
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]
    other_key = b"farm-a:collector-1:WT002"
    a = _payloads(2)
    b = _payloads(3)
    try:
        first, second = await asyncio.gather(
            output.write_encoded_batch(a, key=KEY, stripe=STRIPE),
            output.write_encoded_batch(b, key=other_key, stripe=STRIPE + 1),
        )
        assert first.delivered == first.settled == (0, 1)
        assert second.delivered == second.settled == (0, 1, 2)
        assert not first.error and not second.error
        assert first.successful_attempts + second.successful_attempts == 2
        assert first.failed_attempts + second.failed_attempts == 0
        assert sum(n for _, n in first.successful_latency_weights) == 2
        assert sum(n for _, n in second.successful_latency_weights) == 3
        assert len(producer.submissions) == 2
        records = [builder.records for builder, _, _ in producer.submissions]
        assert records == [
            [(KEY, a[0]), (KEY, a[1]), (other_key, b[0])],
            [(other_key, b[1]), (other_key, b[2])],
        ]
        assert all(future.awaited == 1 for future in producer.futures)
    finally:
        await output.close()


async def test_shared_confirmation_failure_is_not_success_for_either_request(
    producer_env: dict[str, Any],
) -> None:
    producer_env["flags"]["confirm_fails"] = True
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]
    try:
        first, second = await asyncio.gather(
            output.write_encoded_batch(_payloads(2), key=KEY, stripe=STRIPE),
            output.write_encoded_batch(
                _payloads(3), key=b"farm-a:collector-1:WT002", stripe=STRIPE + 1
            ),
        )
        assert len(producer.submissions) == 1
        assert first.delivered == second.delivered == ()
        assert first.settled == second.settled == ()
        assert "not confirmed" in first.error and "not confirmed" in second.error
        assert first.successful_attempts + second.successful_attempts == 0
        assert first.failed_attempts + second.failed_attempts == 1
        assert producer.futures[0].awaited == 1
    finally:
        await output.close()


async def test_merged_partial_submit_failure_keeps_confirmed_prefix(
    producer_env: dict[str, Any],
) -> None:
    producer_env["capacity"]["value"] = 3
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]

    def reject_second() -> None:
        if producer.send_attempts == 1:
            producer_env["flags"]["send_batch_fails"] = True

    producer_env["gates"]["on_send_batch"] = reject_second
    try:
        first, second = await asyncio.gather(
            output.write_encoded_batch(_payloads(2), key=KEY, stripe=STRIPE),
            output.write_encoded_batch(
                _payloads(3), key=b"farm-a:collector-1:WT002", stripe=STRIPE + 1
            ),
        )
        assert first.delivered == first.settled == (0, 1)
        assert first.error == ""
        assert second.delivered == second.settled == (0,)
        assert "not queued" in second.error
        assert first.successful_attempts + second.successful_attempts == 1
        assert first.failed_attempts + second.failed_attempts == 1
        assert len(producer.futures) == 1
        assert producer.futures[0].awaited == 1
    finally:
        await output.close()


async def test_partition_dispatch_does_not_wait_for_prior_broker_confirmation(
    producer_env: dict[str, Any],
) -> None:
    gate = asyncio.Event()
    producer_env["gates"]["confirm_gate"] = gate
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]
    tasks: list[asyncio.Task[Any]] = []
    try:
        tasks.append(
            asyncio.create_task(output.write_encoded_batch(_payloads(1), key=KEY, stripe=STRIPE))
        )
        async with asyncio.timeout(2):
            while not producer.futures or not producer.futures[0].awaited:
                await asyncio.sleep(0)
        tasks.extend(
            [
                asyncio.create_task(
                    output.write_encoded_batch(_payloads(1), key=b"WT002", stripe=STRIPE + 1)
                ),
                asyncio.create_task(
                    output.write_encoded_batch(_payloads(1), key=b"WT003", stripe=STRIPE + 2)
                ),
            ]
        )
        async with asyncio.timeout(2):
            while len(producer.submissions) < 2:
                await asyncio.sleep(0)
        assert len(producer.submissions[1][0].records) == 2
        assert not any(task.done() for task in tasks)
        gate.set()
        results = await asyncio.gather(*tasks)
        assert all(result.delivered == (0,) for result in results)
        assert sum(result.successful_attempts for result in results) == 2
    finally:
        gate.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        await output.close()


async def test_early_request_settles_without_waiting_for_unrelated_builder(
    producer_env: dict[str, Any],
) -> None:
    """A complete early request must release while an unrelated Builder waits."""
    producer_env["capacity"]["value"] = 2
    early_gate = asyncio.Event()
    unrelated_gate = asyncio.Event()
    early_gate.set()
    producer_env["gates"]["confirm_gate"] = early_gate
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]

    def assign_confirmation_gates() -> None:
        producer_env["gates"]["confirm_gate"] = (
            early_gate if not producer.futures else unrelated_gate
        )

    producer_env["gates"]["on_send_batch"] = assign_confirmation_gates
    tasks = [
        asyncio.create_task(output.write_encoded_batch(_payloads(2), key=KEY, stripe=STRIPE)),
        asyncio.create_task(
            output.write_encoded_batch(_payloads(1), key=b"WT002", stripe=STRIPE + 1)
        ),
        asyncio.create_task(
            output.write_encoded_batch(_payloads(1), key=b"WT003", stripe=STRIPE + 2)
        ),
    ]
    try:
        async with asyncio.timeout(2):
            while len(producer.futures) < 2 or not producer.futures[1].awaited:
                await asyncio.sleep(0)
        early_outcome = await asyncio.wait_for(tasks[0], timeout=0.1)
        assert early_outcome.delivered == (0, 1)
        assert not tasks[1].done() and not tasks[2].done()
        unrelated_gate.set()
        outcomes = await asyncio.gather(*tasks)
        assert [outcome.delivered for outcome in outcomes] == [(0, 1), (0,), (0,)]
        assert all(not outcome.error for outcome in outcomes)
    finally:
        unrelated_gate.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        await output.close()


async def test_cross_builder_request_waits_for_partial_confirmation_failure(
    producer_env: dict[str, Any],
) -> None:
    """One confirmed Builder cannot settle a request with another Builder pending."""
    producer_env["capacity"]["value"] = 1
    first_gate = asyncio.Event()
    second_gate = asyncio.Event()
    first_gate.set()
    producer_env["gates"]["confirm_gate"] = first_gate
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]

    def fail_second_confirmation() -> None:
        if producer.futures:
            producer_env["gates"]["confirm_gate"] = second_gate
            producer_env["flags"]["confirm_fails"] = True

    producer_env["gates"]["on_send_batch"] = fail_second_confirmation
    task = asyncio.create_task(output.write_encoded_batch(_payloads(2), key=KEY, stripe=STRIPE))
    try:
        async with asyncio.timeout(2):
            while len(producer.futures) < 2 or not producer.futures[1].awaited:
                await asyncio.sleep(0)
        assert not task.done()
        second_gate.set()
        outcome = await task
        assert outcome.delivered == outcome.settled == (0,)
        assert "not confirmed" in outcome.error
        assert outcome.successful_attempts == 1
        assert outcome.failed_attempts == 1
        assert sum(weight for _latency, weight in outcome.successful_latency_weights) == 1
        assert all(future.awaited == 1 for future in producer.futures)
    finally:
        second_gate.set()
        await asyncio.gather(task, return_exceptions=True)
        await output.close()


async def test_cancelled_caller_and_close_retain_shared_confirmation_ownership(
    producer_env: dict[str, Any],
) -> None:
    gate = asyncio.Event()
    producer_env["gates"]["confirm_gate"] = gate
    output = _output()
    await output.open()
    producer: _FakeProducer = producer_env["producer"]
    first = asyncio.create_task(output.write_encoded_batch(_payloads(1), key=KEY, stripe=STRIPE))
    second = asyncio.create_task(
        output.write_encoded_batch(_payloads(2), key=b"WT002", stripe=STRIPE + 1)
    )
    closing: asyncio.Task[None] | None = None
    try:
        async with asyncio.timeout(2):
            while not producer.futures or not producer.futures[0].awaited:
                await asyncio.sleep(0)
        assert len(producer.futures) == 1
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        assert output._device_locks[STRIPE].locked()  # noqa: SLF001
        assert not second.done()

        closing = asyncio.create_task(output.close())
        await asyncio.sleep(0)
        rejected = await output.write_encoded_batch(_payloads(1), key=b"WT003", stripe=STRIPE + 2)
        assert "not connected" in rejected.error
        assert not closing.done() and not producer.stopped
        gate.set()
        assert (await second).delivered == (0, 1)
        await closing
        assert producer.stopped
        assert producer.futures[0].awaited == 1
        assert not output._device_locks[STRIPE].locked()  # noqa: SLF001
    finally:
        gate.set()
        await asyncio.gather(first, second, return_exceptions=True)
        if closing is not None:
            await closing
        else:
            await output.close()


@pytest.mark.parametrize(
    ("max_batch_size", "expect_linger"),
    [(160, False), (1024, True)],
)
async def test_partition_wave_respects_only_needed_coalescing_delay(
    monkeypatch: pytest.MonkeyPatch,
    producer_env: dict[str, Any],
    max_batch_size: int,
    expect_linger: bool,
) -> None:
    """A full Builder flushes immediately; a partial wave still coalesces."""
    from sink_service.infrastructure.adapters.outbound import realtime_adapters

    output = KafkaOutput(
        servers=["127.0.0.1:9092"],
        topic=TOPIC,
        timeout_ms=10000,
        linger_ms=10,
        max_batch_size=max_batch_size,
    )
    await output.open()
    sleep = asyncio.sleep
    delays: list[float] = []

    async def tracked_sleep(delay: float) -> None:
        delays.append(delay)
        await sleep(0)

    monkeypatch.setattr(realtime_adapters.asyncio, "sleep", tracked_sleep)
    loop = asyncio.get_running_loop()
    result: asyncio.Future[Any] = loop.create_future()
    output._partition_queues[3] = [_KafkaWrite(KEY, (b"x" * 160,), result, time.perf_counter())]
    task = asyncio.create_task(output._drain_partition(3, output._producer))
    output._partition_workers[3] = task
    try:
        await asyncio.wait_for(task, timeout=2)
        await asyncio.wait_for(result, timeout=2)
        assert result.result().delivered == (0,)
        assert (0.01 in delays) is expect_linger
        assert len(producer_env["producer"].submissions) == 1
    finally:
        await output.close()
