"""独立消费运行记录。按历史身份解析并以复合主键幂等写入。"""

from __future__ import annotations

import asyncio
import json
import os
from collections import Counter
from collections.abc import Iterator
from functools import lru_cache
from importlib import import_module
from pathlib import Path
from typing import Any

from core.configuration.record_catalog import MODULES, Catalog, Task, history
from core.configuration.run_records import BATCH, HEADER, frames
from core.infrastructure.record_runtime import key, topic, verified

METRICS: Counter[str] = Counter()
load_layout = lru_cache(maxsize=256)(history)


class Tables:
    """每个任务的保留期由独立 TDengine 库执行。"""

    def __init__(self, root: Path, catalog: Catalog) -> None:
        self.root = root
        self.farm = catalog.farm
        self.db: Any = None
        self.driver = import_module("taosws")
        self.ready: set[str] = set()

    def close(self) -> None:
        if self.db is not None:
            self.db.close()

    def table(self, task: Task) -> str:
        module = MODULES[task.role]
        db = f"wr_{self.farm.encode().hex()}_{module}_{task.task}"
        return f"{db}.records"

    def open(self) -> None:
        if self.db is None:
            self.db = self.driver.connect(
                host=os.environ["WIND_HUB_RECORD_TDENGINE"],
                port=int(os.getenv("WIND_HUB_RECORD_TD_PORT", "6041")),
                user=os.environ["WIND_HUB_TDENGINE_USER"],
                password=os.environ["TDENGINE_PASSWORD"],
                read_timeout="5",
            )

    def write(self, task: Task, rows: list[bytes]) -> None:
        values = []
        for row in rows:
            head = HEADER.unpack_from(row)
            if head[2:4] != (MODULES[task.role], task.task):
                raise ValueError("任务身份不匹配")
            load_layout(self.root, head[2:6]).decode(row)
            values.append((*head, row[HEADER.size :]))
        self.open()
        tb = self.table(task)
        if tb not in self.ready:
            name = tb.split(".")[0]
            self.db.execute(
                f"create database if not exists {name} precision 'us' duration 1d "
                f"keep {task.keep_days}d vgroups 1 wal_level 2 wal_fsync_period 0"
            )
            self.db.execute(
                f"create table if not exists {tb} (start_time timestamp,record_id "
                f"bigint composite key,module_id smallint,task_id int,schema_id "
                f"int,config_id bigint,finish_time timestamp,payload "
                f"varbinary(60000))"
            )
            self.db.execute(f"alter database {name} keep {task.keep_days}d")
            self.ready.add(tb)
        d = self.driver
        funcs = (
            d.micros_timestamps_to_column,
            d.big_ints_to_column,
            d.small_ints_to_column,
            d.ints_to_column,
            d.ints_to_column,
            d.big_ints_to_column,
            d.micros_timestamps_to_column,
            d.varbinary_to_column,
        )
        stmt = self.db.stmt2_statement()
        try:
            stmt.prepare(f"insert into {tb} values (?,?,?,?,?,?,?,?)")
            columns = [
                fn(list(col)) for fn, col in zip(funcs, zip(*values, strict=True), strict=True)
            ]
            stmt.bind([d.stmt2_bind_param_view(table_name=None, tags=None, columns=columns)])
            if stmt.execute() != len(values):
                raise RuntimeError("写入条数不一致")
        finally:
            stmt.close()

    def query(
        self, task: Task, start: int, end: int, rid: int = 0, limit: int = 500
    ) -> Iterator[dict[str, Any]]:
        if (
            any(type(x) is not int for x in (start, end, rid, limit))
            or not 0 < start < end
            or not 1 <= limit <= 500
            or rid < 0
        ):
            raise ValueError("记录查询范围无效")
        self.open()
        database, name = self.table(task).split(".")
        if not list(
            self.db.query(
                "SELECT table_name FROM information_schema.ins_tables "
                f"WHERE db_name='{database}' AND table_name='{name}'"
            )
        ):
            return
        where = f"start_time>={start} and start_time<{end}"
        if rid:
            where += f" and record_id={rid}"
        revision = None
        axes: dict[str, int] = {}
        points: list[str] = []
        for row in self.db.query(
            f"select cast(start_time as bigint), "
            f"record_id,module_id,task_id,schema_id,config_id,cast(finish_time "
            f"as bigint),payload from {self.table(task)} where {where} order by "
            f"start_time,record_id limit {limit}"
        ):
            layout = load_layout(self.root, row[2:6])
            if layout.key[:2] != (MODULES[task.role], task.task):
                raise ValueError("记录范围不匹配")
            decoded = layout.decode(HEADER.pack(*row[:7]) + row[7])
            if layout.revision != revision:
                revision = layout.revision
                _, axes, points = json.loads(revision)
            yield {
                "start_time": row[0],
                "record_id": str(row[1]),
                "schema_id": row[4],
                "config_id": str(row[5]),
                "finish_time": row[6],
                "devices": layout.devices,
                "points": points,
                "axes": axes,
                "values": decoded,
            }


def _pages(messages: list[Any], task: Task) -> Iterator[list[bytes]]:
    """同分区整消息合批。每个信封独立验签、解帧，不跨消息补齐残帧。"""
    page: list[bytes] = []
    size = 0
    for message in messages:
        body = verified(message.value, message.topic, key(task.role))
        rows = frames(body)
        if page and (size + len(body) > BATCH or len(page) + len(rows) > 128):
            yield page
            page = []
            size = 0
        page.extend(rows)
        size += len(body)
    if page:
        yield page


async def consume(root: Path, catalog: Catalog) -> None:
    tasks = {topic(catalog.farm, t.role): t for t in catalog.tasks}
    if not tasks:
        return
    consumer = import_module("aiokafka").AIOKafkaConsumer(
        *tasks,
        bootstrap_servers=os.environ["WIND_HUB_RECORD_KAFKA"],
        group_id="record_storage_" + catalog.farm,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )
    tables = None
    try:
        await consumer.start()
        while True:
            batches = await consumer.getmany(timeout_ms=250, max_records=128)
            if not batches:
                continue
            counts: Counter[str] = Counter()
            for messages in batches.values():
                if not messages:
                    continue
                task = tasks[messages[0].topic]
                for rows in _pages(messages, task):
                    if task.store:
                        if tables is None:
                            tables = Tables(root, catalog)
                        # 原生写入期间继续调度 Kafka 心跳，退出前须等在途调用释放连接。
                        write = asyncio.create_task(asyncio.to_thread(tables.write, task, rows))
                        try:
                            await asyncio.shield(write)
                        except asyncio.CancelledError:
                            await asyncio.gather(write, return_exceptions=True)
                            raise
                        counts["written"] += len(rows)
                    else:
                        counts["discarded"] += len(rows)
            await consumer.commit()
            METRICS.update(counts)
    finally:
        if tables:
            tables.close()
        await consumer.stop()
