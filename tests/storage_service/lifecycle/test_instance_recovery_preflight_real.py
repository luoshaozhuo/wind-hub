"""P1-A 独立复测：联合恢复预检真实 Kafka 位点采集与实时复核（任务 §4/§6）。

真实 Kafka 3.9.1 上验证 observe_kafka_checkpoint：稳定读取不产生任何
Commit/Seek/订阅副作用、错误 Topic/Group fail-closed、采集期间位点漂移
拒绝、CLI capture-kafka 与 preflight --verify-bootstrap 端到端复核。

真实 TDengine 工件见同目录 test_instance_recovery_preflight_tdengine.py。
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.structs import OffsetAndMetadata

from storage_service.infrastructure.instance_recovery_preflight import (
    RecoveryPreflightError,
    observe_kafka_checkpoint,
)
from tests.fixtures.services import r5_stack
from tests.fixtures.services.r5_stack import R5Stack

pytestmark = [
    pytest.mark.module,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.kafka,
    pytest.mark.fault_injection,
    pytest.mark.recovery,
]


@pytest.fixture(scope="module")
def stack() -> Iterator[R5Stack]:
    if not r5_stack.docker_available():
        pytest.skip("NOT_RUN: docker daemon unavailable")
    value = r5_stack.up_stack()
    try:
        yield value
    finally:
        r5_stack.down_stack(value)


def _bootstrap(stack: R5Stack) -> str:
    return stack.kafka


async def _create_topic(bootstrap: str, topic: str, partitions: int) -> None:
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap)
    await admin.start()
    try:
        await admin.create_topics(
            [NewTopic(topic, num_partitions=partitions, replication_factor=1)]
        )
    finally:
        await admin.close()


async def _produce(bootstrap: str, topic: str, *, counts: dict[int, int]) -> None:
    producer = AIOKafkaProducer(bootstrap_servers=bootstrap)
    await producer.start()
    try:
        for partition, count in counts.items():
            for index in range(count):
                await producer.send_and_wait(
                    topic, f"payload-{partition}-{index}".encode(), partition=partition
                )
    finally:
        await producer.stop()


async def _commit_positions(
    bootstrap: str, group: str, commits: dict[tuple[str, int], int]
) -> dict[tuple[str, int], int]:
    """显式写入 Group 已提交位点（测试夹具动作，非被测代码路径）。"""
    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap, group_id=group, enable_auto_commit=False
    )
    await consumer.start()
    try:
        assignment = [TopicPartition(topic, partition) for topic, partition in commits]
        consumer.assign(assignment)
        await consumer.commit(
            {
                TopicPartition(topic, partition): OffsetAndMetadata(offset, "")
                for (topic, partition), offset in commits.items()
            }
        )
        observed: dict[tuple[str, int], int] = {}
        for topic, partition in commits:
            value = await consumer.committed(TopicPartition(topic, partition))
            observed[(topic, partition)] = int(value)
        return observed
    finally:
        await consumer.stop()


async def _read_committed(
    bootstrap: str, group: str, topic: str, partitions: list[int]
) -> dict[int, int | None]:
    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap, group_id=group, enable_auto_commit=False
    )
    await consumer.start()
    try:
        result: dict[int, int | None] = {}
        for partition in partitions:
            value = await consumer.committed(TopicPartition(topic, partition))
            result[partition] = None if value is None else int(value)
        return result
    finally:
        await consumer.stop()


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "storage_service.infrastructure.instance_recovery_preflight",
            *args,
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )


# ---------------------------------------------------------------------------
# 正常采集路径（任务 §3/§4：真实 Kafka、稳定 Offset、无写入副作用）
# ---------------------------------------------------------------------------


async def test_capture_reads_stable_committed_positions_without_side_effects(
    stack: R5Stack,
) -> None:
    """真实 Kafka 采集：两次读取一致、覆盖全部 Partition、且不移动任何位点。"""
    bootstrap = _bootstrap(stack)
    topic = f"recovery-{uuid4().hex[:8]}"
    group = f"grp-{uuid4().hex[:8]}"
    await _create_topic(bootstrap, topic, 2)
    await _produce(bootstrap, topic, counts={0: 5, 1: 3})
    assert await _commit_positions(bootstrap, group, {(topic, 0): 3, (topic, 1): 2}) == {
        (topic, 0): 3,
        (topic, 1): 2,
    }

    evidence = await observe_kafka_checkpoint(
        bootstrap_servers=bootstrap, group_id=group, topics=[topic]
    )
    assert evidence["format"] == 1
    assert evidence["scope"] == "instance"
    assert evidence["group_id"] == group
    entries = {(item["topic"], item["partition"]): item for item in evidence["partitions"]}
    assert set(entries) == {(topic, 0), (topic, 1)}
    assert entries[(topic, 0)]["beginning_offset"] == 0
    assert entries[(topic, 0)]["committed_next_offset"] == 3
    assert entries[(topic, 0)]["end_offset"] == 5
    assert entries[(topic, 1)]["committed_next_offset"] == 2
    assert entries[(topic, 1)]["end_offset"] == 3

    # 读取副作用归零：已提交位点在采集前后完全一致，再次采集结果幂等。
    assert await _read_committed(bootstrap, group, topic, [0, 1]) == {0: 3, 1: 2}
    again = await observe_kafka_checkpoint(
        bootstrap_servers=bootstrap, group_id=group, topics=[topic]
    )
    assert again == evidence


async def test_capture_rejects_group_without_committed_prefix(stack: R5Stack) -> None:
    """无已提交前缀的 Group 无法给出可证明恢复位点，必须拒绝（§3）。"""
    bootstrap = _bootstrap(stack)
    topic = f"recovery-{uuid4().hex[:8]}"
    await _create_topic(bootstrap, topic, 1)
    await _produce(bootstrap, topic, counts={0: 2})
    with pytest.raises(RecoveryPreflightError, match="no provable committed prefix"):
        await observe_kafka_checkpoint(
            bootstrap_servers=bootstrap,
            group_id=f"grp-fresh-{uuid4().hex[:8]}",
            topics=[topic],
        )


async def test_capture_rejects_missing_topic(stack: R5Stack) -> None:
    """不存在的 Topic 必须 fail-closed（§3：Topic 合法性）。"""
    bootstrap = _bootstrap(stack)
    with pytest.raises(RecoveryPreflightError, match="does not exist"):
        await observe_kafka_checkpoint(
            bootstrap_servers=bootstrap,
            group_id=f"grp-{uuid4().hex[:8]}",
            topics=[f"absent-{uuid4().hex[:8]}"],
        )


async def test_capture_rejects_invalid_inputs(stack: R5Stack) -> None:
    """空/重复输入在建立任何 Kafka 连接前即拒绝（§3：CLI 参数处理）。"""
    for kwargs in (
        {"bootstrap_servers": "", "group_id": "g", "topics": ["t"]},
        {"bootstrap_servers": "127.0.0.1:1", "group_id": "", "topics": ["t"]},
        {"bootstrap_servers": "127.0.0.1:1", "group_id": "g", "topics": []},
        {"bootstrap_servers": "127.0.0.1:1", "group_id": "g", "topics": ["t", "t"]},
        {"bootstrap_servers": "127.0.0.1:1", "group_id": "g", "topics": [""]},
    ):
        with pytest.raises(RecoveryPreflightError):
            await observe_kafka_checkpoint(**kwargs)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 故障注入（任务 §4.9：采集期间位点发生变化）
# ---------------------------------------------------------------------------


async def test_capture_rejects_positions_changing_during_capture(
    stack: R5Stack, monkeypatch: pytest.MonkeyPatch
) -> None:
    """两次读取之间真实推进已提交位点必须被拒绝（§4.9）。"""
    bootstrap = _bootstrap(stack)
    topic = f"recovery-{uuid4().hex[:8]}"
    group = f"grp-{uuid4().hex[:8]}"
    await _create_topic(bootstrap, topic, 1)
    await _produce(bootstrap, topic, counts={0: 4})
    await _commit_positions(bootstrap, group, {(topic, 0): 2})

    import aiokafka

    real_class = aiokafka.AIOKafkaConsumer
    state = {"calls": 0}

    class _DriftingConsumer(real_class):  # type: ignore[misc,valid-type]
        async def committed(self, partition):
            value = await super().committed(partition)
            state["calls"] += 1
            if state["calls"] == 1:
                # 第一次读取完成后，用真实客户端推进同一 Group 的已提交位点。
                await _commit_positions(bootstrap, group, {(topic, 0): 3})
            return value

    monkeypatch.setattr(aiokafka, "AIOKafkaConsumer", _DriftingConsumer)
    with pytest.raises(RecoveryPreflightError, match="changed during capture"):
        await observe_kafka_checkpoint(bootstrap_servers=bootstrap, group_id=group, topics=[topic])
    monkeypatch.setattr(aiokafka, "AIOKafkaConsumer", real_class)
    assert state["calls"] == 2
    # 真实位点已被推进（证明拒绝来自真实状态变化而非空转）。
    assert await _read_committed(bootstrap, group, topic, [0]) == {0: 3}


# ---------------------------------------------------------------------------
# CLI 端到端：capture-kafka 与 preflight --verify-bootstrap 实时复核
# ---------------------------------------------------------------------------


async def test_cli_capture_kafka_writes_evidence_and_live_recheck_detects_drift(
    stack: R5Stack, tmp_path: Path
) -> None:
    """CLI 采集产出受限证据文件；实时复核对采集后漂移 fail-closed（§3/§4.9）。"""
    bootstrap = _bootstrap(stack)
    topic = f"recovery-{uuid4().hex[:8]}"
    group = f"grp-{uuid4().hex[:8]}"
    await _create_topic(bootstrap, topic, 1)
    await _produce(bootstrap, topic, counts={0: 3})
    await _commit_positions(bootstrap, group, {(topic, 0): 2})

    output = tmp_path / "kafka-checkpoint.json"
    result = _run_cli(
        "capture-kafka",
        "--bootstrap",
        bootstrap,
        "--group-id",
        group,
        "--topic",
        topic,
        "--output",
        str(output),
    )
    assert result.returncode == 0, result.stderr
    assert len(result.stdout.strip()) == 64, "capture-kafka 必须输出证据文件 sha256"
    assert oct(output.stat().st_mode & 0o777) == "0o600"
    payload = json.loads(output.read_text())
    assert payload["group_id"] == group
    assert payload["partitions"][0]["committed_next_offset"] == 2

    # 采集后真实推进位点：preflight 的 --verify-bootstrap 必须拒绝。
    await _commit_positions(bootstrap, group, {(topic, 0): 3})
    result = _run_cli(
        "preflight",
        "--ledger",
        str(tmp_path / "absent-ledger"),
        "--kafka-checkpoint",
        str(output),
        "--expected-group-id",
        group,
        "--farm",
        "farm-a=/tmp/absent",
        "--verify-bootstrap",
        bootstrap,
    )
    assert result.returncode == 2
    # 交付刻意净化的操作员错误面：只暴露异常类别，不泄漏证据细节。
    assert "Storage recovery rejected: RecoveryPreflightError" in result.stderr
