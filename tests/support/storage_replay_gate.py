"""仅在离线恢复集成测试子进程内，暂停首批重放直至父进程完成查询。"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

from aiokafka import TopicPartition

from storage_service.infrastructure.adapters.outbound.kafka_consumer import KafkaStorageConsumer
from storage_service.main import main


def run(gate: Path, topic: str) -> int:
    """只延迟实际重放，不设置恢复状态，不模拟查询或提交结果。"""
    original = KafkaStorageConsumer._process_partition_inner
    release = gate / "release"

    async def gated(
        consumer: KafkaStorageConsumer, tp: TopicPartition, *args: Any, **kwargs: Any
    ) -> None:
        target = consumer._replay_targets.get(tp)
        if tp == TopicPartition(topic, 0) and target is not None and not release.exists():
            marker = gate / "target.tmp"
            marker.write_text(str(target), encoding="ascii")
            marker.replace(gate / "target")
            async with asyncio.timeout(60):
                while not release.exists():
                    await asyncio.sleep(0.01)
        await original(consumer, tp, *args, **kwargs)

    with patch.object(KafkaStorageConsumer, "_process_partition_inner", gated):
        return main()


if __name__ == "__main__":
    raise SystemExit(run(Path(sys.argv[1]), sys.argv[2]))
