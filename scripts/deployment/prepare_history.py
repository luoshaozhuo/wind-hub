"""按单一 Kafka 集群的部署定义建缺失主题，禁止原地重分区。"""

from __future__ import annotations

import argparse
import asyncio
import sqlite3
from contextlib import closing
from importlib import import_module
from pathlib import Path

from core.configuration.record_catalog import Catalog
from core.infrastructure.record_runtime import topic


def plan(database: Path, records: Path | None = None) -> dict[str, int]:
    """以只读方式检查同一主题的所有分发目标。"""
    result: dict[str, int] = {}
    with closing(
        sqlite3.connect(database.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    ) as db:
        for name, count in db.execute("SELECT topic, partitions FROM inst_sink_ext_kafka"):
            if name.startswith("wh.records.") or result.setdefault(name, count) != count:
                raise ValueError(f"主题冲突 {name}")
        if records:
            catalog = Catalog.load(records)
            if not db.execute("SELECT 1 FROM dev_farm WHERE id=?", (catalog.farm,)).fetchone():
                raise ValueError("运行记录风场未配置")
            for task in catalog.tasks:
                result[topic(catalog.farm, task.role)] = 1
    return result


async def prepare(broker: str, topics: dict[str, int], replicas: int) -> None:
    admin = import_module("aiokafka.admin")
    client = admin.AIOKafkaAdminClient(bootstrap_servers=broker)
    try:
        await client.start()
        existing = set(await client.list_topics())
        missing = [
            admin.NewTopic(name, n, replicas) for name, n in topics.items() if name not in existing
        ]
        if missing:
            await client.create_topics(missing)
        for _ in range(30):
            details = await client.describe_topics(list(topics))
            actual = {
                entry["topic"]: len(entry["partitions"])
                for entry in details
                if not entry["error_code"]
            }
            if actual == topics:
                return
            if any(count and topics[name] != count for name, count in actual.items()):
                break
            await asyncio.sleep(0.2)
        raise ValueError(f"实际分区 {actual} 不符，拒绝上线，预期 {topics}")
    finally:
        await client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--records", type=Path)
    parser.add_argument("--broker", required=True)
    parser.add_argument("--replicas", type=int, default=1)
    args = parser.parse_args()
    asyncio.run(prepare(args.broker, plan(args.database, args.records), args.replicas))
