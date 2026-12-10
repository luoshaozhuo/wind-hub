"""激活前历史数据核验与 Kafka Owner 边界独立复测（任务 §5/§6）。

真实 TDengine 3.3.6.13 双实例（冻结源/隔离目标）逐行值级比对矩阵：
Schema/TAG/时间/NULL/质量位图/数值逐列一致、缺行增行拒绝、同数异值拒绝
（证明不以 COUNT(*) 替代）、预算耗尽拒绝而非截断、SQL/连接异常闭合、
源端比较期间写入可被识别。真实 Kafka 3.9.1 验证空 Group 检查的实际返回
结构、活动 Consumer/Rebalance/未知组拒绝、撤销后重入竞态、无
Commit/Seek 副作用，并以反例证明空 Group 不构成 TDengine 写入围栏。
"""

from __future__ import annotations

import asyncio
import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from storage_service.domain.wide_schema import WideSchema
from storage_service.infrastructure.instance_recovery_admission import (
    compare_frozen_history,
    require_empty_kafka_group,
)
from storage_service.infrastructure.instance_recovery_preflight import (
    RecoveryPreflightError,
)
from tests.fixtures.services import r5_stack
from tests.fixtures.services.r5_stack import R5Stack

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.kafka,
    pytest.mark.fault_injection,
    pytest.mark.safety,
]


class _Node:
    def __init__(self, container: str, host: str, port: int) -> None:
        self.container = container
        self.host = host
        self.port = port


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_ready(node: _Node, deadline: float) -> None:
    import taosws

    last: Exception | None = None
    while time.monotonic() < deadline:
        try:
            connection = taosws.connect(
                user="root",
                password="taosdata",
                host=node.host,
                port=node.port,
                read_timeout="5s",
            )
            try:
                list(connection.query("SELECT SERVER_VERSION()"))
            finally:
                connection.close()
            return
        except Exception as exc:  # noqa: BLE001 - 启动窗口
            last = exc
            time.sleep(1.0)
    raise AssertionError(f"TDengine node not ready: {last}")


def _start_tdengine() -> _Node:
    port = _free_port()
    container = f"stage-b-adm-{uuid4().hex[:8]}"
    created = subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            container,
            "-p",
            f"127.0.0.1:{port}:6041",
            "tdengine/tdengine:3.3.6.13",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if created.returncode != 0:
        pytest.skip(f"NOT_RUN: cannot start TDengine node: {created.stderr.strip()}")
    node = _Node(container, "127.0.0.1", port)
    _wait_ready(node, time.monotonic() + 90)
    return node


@pytest.fixture
def pair() -> Iterator[tuple[_Node, _Node]]:
    """真实 TDengine 双实例：冻结源 + 隔离恢复目标。"""
    if not r5_stack.docker_available():
        pytest.skip("NOT_RUN: docker daemon unavailable")
    source = _start_tdengine()
    target = _start_tdengine()
    try:
        yield source, target
    finally:
        for node in (source, target):
            subprocess.run(["docker", "rm", "-f", node.container], capture_output=True, timeout=60)


@pytest.fixture(scope="module")
def stack() -> Iterator[R5Stack]:
    if not r5_stack.docker_available():
        pytest.skip("NOT_RUN: docker daemon unavailable")
    value = r5_stack.up_stack()
    try:
        yield value
    finally:
        r5_stack.down_stack(value)


def _connect(node: _Node) -> Any:
    import taosws

    return taosws.connect(
        user="root",
        password="taosdata",
        host=node.host,
        port=node.port,
        read_timeout="30s",
    )


def _sql(node: _Node, statement: str) -> None:
    connection = _connect(node)
    try:
        connection.execute(statement)
    finally:
        connection.close()


def _rows(node: _Node, statement: str) -> list[list[Any]]:
    connection = _connect(node)
    try:
        return [list(row) for row in connection.query(statement)]
    finally:
        connection.close()


_FARM = "farm-a"
_DATABASE = WideSchema.database_name(_FARM)
_TABLE = "tb_wtg_01_0123456789abcdef"
_QUALIFIED = f"{_DATABASE}.{_TABLE}"


def _create_history(
    node: _Node,
    *,
    rows: list[tuple[str, float | None, bytes | None]],
    tag_value: str = "wtg-01",
    extra_column: bool = False,
) -> None:
    _sql(node, f"CREATE DATABASE IF NOT EXISTS {_DATABASE}")
    columns = "ts TIMESTAMP, p0 DOUBLE, quality VARBINARY(2)"
    if extra_column:
        columns += ", p1 DOUBLE"
    _sql(
        node,
        f"CREATE STABLE IF NOT EXISTS {_DATABASE}.st_fixture ({columns}) "
        "TAGS (device_id VARCHAR(128), data_level TINYINT)",
    )
    _sql(
        node,
        f"CREATE TABLE IF NOT EXISTS {_QUALIFIED} USING {_DATABASE}.st_fixture "
        f"TAGS ('{tag_value}', 2)",
    )
    for ts, value, quality in rows:
        value_sql = "NULL" if value is None else repr(value)
        # taosws SQL 只接受字符串字面量写入 VARBINARY（字节透传）；
        # 位图内容用可打印字节表示，字节级保真由比对本身证明。
        quality_sql = "NULL" if quality is None else f"'{quality.decode('ascii')}'"
        tail = ", NULL" if extra_column else ""
        _sql(
            node,
            f"INSERT INTO {_QUALIFIED} VALUES ('{ts}', {value_sql}, {quality_sql}{tail})",
        )


_BASE_ROWS = [
    ("2026-12-09 00:00:00.000000", 1.5, b"q1"),
    ("2026-12-09 00:00:00.100000", 2.5, b"q2"),
    ("2026-12-09 00:00:00.200000", None, None),
    ("2026-12-09 00:00:00.300000", 4.25, b"q4"),
]


def _farm_tables() -> dict[str, tuple[str, ...]]:
    return {_FARM: (_QUALIFIED,)}


def _compare(source: _Node, target: _Node, **kwargs: Any) -> dict[str, int]:
    return compare_frozen_history(
        source_host=source.host,
        source_port=source.port,
        target_host=target.host,
        target_port=target.port,
        user="root",
        password="taosdata",
        farm_tables=_farm_tables(),
        **kwargs,
    )


# ---------------------------------------------------------------------------
# §5 值级一致性矩阵
# ---------------------------------------------------------------------------


def test_identical_history_verifies_with_real_taosws_types(
    pair: tuple[_Node, _Node],
) -> None:
    """同构历史逐行一致通过；并实证 taosws 真实返回类型（§5.2-§5.7/§5 重点）。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    _create_history(target, rows=_BASE_ROWS)
    counts = _compare(source, target)
    assert counts == {_QUALIFIED: len(_BASE_ROWS)}
    # 真实返回类型核实：时间戳字符串、DOUBLE 浮点、VARBINARY 字节、NULL None。
    sample = _rows(source, f"SELECT * FROM {_QUALIFIED} ORDER BY ts ASC")
    assert isinstance(sample[0][0], str), f"ts 实际类型 {type(sample[0][0])}"
    assert isinstance(sample[0][1], float)
    assert isinstance(sample[0][2], bytes)
    assert sample[2][1] is None and sample[2][2] is None


def test_source_and_target_endpoint_must_differ(pair: tuple[_Node, _Node]) -> None:
    """原始与隔离目标必须不同（§5.1）。"""
    source, _ = pair
    with pytest.raises(RecoveryPreflightError, match="must differ"):
        _compare(source, source)


def test_schema_mismatch_is_rejected(pair: tuple[_Node, _Node]) -> None:
    """完整历史 Schema 一致（§5.2）：目标多一列即拒绝。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    _create_history(target, rows=_BASE_ROWS, extra_column=True)
    with pytest.raises(RecoveryPreflightError, match="schema mismatch"):
        _compare(source, target)


def test_tag_mismatch_is_rejected(pair: tuple[_Node, _Node]) -> None:
    """TAG/Device 归属一致（§5.4）：TAG 值漂移即拒绝。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS, tag_value="wtg-01")
    _create_history(target, rows=_BASE_ROWS, tag_value="wtg-99")
    with pytest.raises(RecoveryPreflightError, match="tags mismatch"):
        _compare(source, target)


def test_same_row_count_with_different_value_is_rejected(
    pair: tuple[_Node, _Node],
) -> None:
    """同数异值必须拒绝——不得以 COUNT(*) 相等替代值级一致性（§5.6/§5.9）。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    tampered = list(_BASE_ROWS)
    tampered[1] = (tampered[1][0], 999.5, tampered[1][2])
    _create_history(target, rows=tampered)
    with pytest.raises(RecoveryPreflightError, match="history differs"):
        _compare(source, target)


def test_missing_and_extra_rows_are_rejected(pair: tuple[_Node, _Node]) -> None:
    """缺行/增行/错误覆盖均拒绝（§5.8）。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    # 缺行：目标少一行。
    _create_history(target, rows=_BASE_ROWS[:3])
    with pytest.raises(RecoveryPreflightError, match="history differs"):
        _compare(source, target)
    # 增行：目标多一行（同 ts 覆盖差异与新 ts 增行均计入）。
    _sql(target, f"INSERT INTO {_QUALIFIED} VALUES ('2026-12-09 00:00:00.300000', 4.25, 'q4')")
    _sql(target, f"INSERT INTO {_QUALIFIED} VALUES ('2026-12-09 00:00:00.050000', 0.5, 'q0')")
    with pytest.raises(RecoveryPreflightError, match="history differs"):
        _compare(source, target)


def test_null_and_quality_bitmap_differences_are_rejected(
    pair: tuple[_Node, _Node],
) -> None:
    """NULL 与 Quality Bitmap 逐字节一致（§5.7）。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    drifted = list(_BASE_ROWS)
    drifted[2] = (drifted[2][0], 7.0, drifted[2][2])  # NULL → 值
    drifted[3] = (drifted[3][0], drifted[3][1], b"q9")  # 质量位图漂移
    _create_history(target, rows=drifted)
    with pytest.raises(RecoveryPreflightError, match="history differs"):
        _compare(source, target)


def test_row_budget_exhaustion_rejects_instead_of_truncating(
    pair: tuple[_Node, _Node],
) -> None:
    """达到比较预算必须拒绝，不得截断后宣布完成（§5.10）。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    _create_history(target, rows=_BASE_ROWS)
    result: dict[str, int] | None = None
    with pytest.raises(RecoveryPreflightError, match="row budget exhausted"):
        result = _compare(source, target, max_rows=2)
    assert result is None, "预算耗尽绝不返回部分成功结果"


def test_invalid_table_identifiers_and_sql_errors_fail_closed(
    pair: tuple[_Node, _Node],
) -> None:
    """非法表标识与 SQL 异常 fail-closed（§5.11）。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    _create_history(target, rows=_BASE_ROWS)
    for bad_tables in (
        {_FARM: ("tb_not_in_database",)},
        {_FARM: (f"{_DATABASE}.tb_x; DROP TABLE {_QUALIFIED}",)},
        {_FARM: ("other_db.tb_x",)},
    ):
        with pytest.raises(RecoveryPreflightError, match="invalid historical table identifier"):
            compare_frozen_history(
                source_host=source.host,
                source_port=source.port,
                target_host=target.host,
                target_port=target.port,
                user="root",
                password="taosdata",
                farm_tables=bad_tables,
            )
    # 不存在的表（合法标识）：真实 SQL 异常必须传播而非伪造一致。
    import taosws

    with pytest.raises(taosws.Error):
        compare_frozen_history(
            source_host=source.host,
            source_port=source.port,
            target_host=target.host,
            target_port=target.port,
            user="root",
            password="taosdata",
            farm_tables={_FARM: (f"{_DATABASE}.tb_absent_{uuid4().hex[:8]}",)},
        )
    # 空 Farm 表集拒绝。
    with pytest.raises(RecoveryPreflightError, match="no physical tables"):
        compare_frozen_history(
            source_host=source.host,
            source_port=source.port,
            target_host=target.host,
            target_port=target.port,
            user="root",
            password="taosdata",
            farm_tables={_FARM: ()},
        )


def test_source_write_during_comparison_is_detected(
    pair: tuple[_Node, _Node], monkeypatch: pytest.MonkeyPatch
) -> None:
    """比较期间源端写入→行集漂移被识别并拒绝（§5.12）。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    _create_history(target, rows=_BASE_ROWS)
    import storage_service.infrastructure.instance_recovery_admission as module

    real_open = module._open_readonly_tdengine
    state = {"calls": 0}

    class _WritingSource:
        def __init__(self, real: Any) -> None:
            self._real = real

        def query(self, sql: str) -> Any:
            state["calls"] += 1
            if state["calls"] == 3:  # 行游标建立后向源端追加一行
                _sql(
                    source,
                    f"INSERT INTO {_QUALIFIED} VALUES ('2026-12-09 00:00:00.400000', 5.5, 'q5')",
                )
            return self._real.query(sql)

        def close(self) -> None:
            self._real.close()

    def injected_open(host: str, port: int, user: str, password: str) -> Any:
        connection = real_open(host, port, user, password)
        return _WritingSource(connection) if host == source.host else connection

    monkeypatch.setattr(module, "_open_readonly_tdengine", injected_open)
    with pytest.raises(RecoveryPreflightError, match="history differs"):
        _compare(source, target)


def test_comparison_closes_both_connections_on_any_path(
    pair: tuple[_Node, _Node], monkeypatch: pytest.MonkeyPatch
) -> None:
    """异常/拒绝路径必须关闭两端连接（§5.11 资源关闭）。"""
    source, target = pair
    _create_history(source, rows=_BASE_ROWS)
    _create_history(target, rows=_BASE_ROWS[:3])
    import storage_service.infrastructure.instance_recovery_admission as module

    real_open = module._open_readonly_tdengine
    opened: list[Any] = []

    class _Tracked:
        def __init__(self, real: Any) -> None:
            self._real = real
            self.was_closed = False

        def query(self, sql: str) -> Any:
            return self._real.query(sql)

        def close(self) -> None:
            self.was_closed = True
            self._real.close()

    def tracking_open(host: str, port: int, user: str, password: str) -> Any:
        tracked = _Tracked(real_open(host, port, user, password))
        opened.append(tracked)
        return tracked

    monkeypatch.setattr(module, "_open_readonly_tdengine", tracking_open)
    with pytest.raises(RecoveryPreflightError):
        _compare(source, target)  # 目标少一行 → 比对拒绝
    assert len(opened) == 2
    assert all(item.was_closed for item in opened), "两端连接必须关闭"


# ---------------------------------------------------------------------------
# §6 Kafka Group 边界
# ---------------------------------------------------------------------------


async def _commit_positions(bootstrap: str, group: str, topic: str) -> None:
    from aiokafka import AIOKafkaConsumer, TopicPartition
    from aiokafka.structs import OffsetAndMetadata

    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap, group_id=group, enable_auto_commit=False
    )
    await consumer.start()
    try:
        tp = TopicPartition(topic, 0)
        consumer.assign([tp])
        await consumer.commit({tp: OffsetAndMetadata(1, "")})
    finally:
        await consumer.stop()


async def _group_snapshot(bootstrap: str, group: str) -> dict[str, Any]:
    from aiokafka.admin import AIOKafkaAdminClient

    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap)
    await admin.start()
    try:
        replies = await admin.describe_consumer_groups([group])
        return {
            "groups": [g for reply in replies for g in reply.to_object().get("groups", [])],
        }
    finally:
        await admin.close()


def _wait_empty(bootstrap: str, group: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        import asyncio

        snapshot = asyncio.run(_group_snapshot(bootstrap, group))
        groups = snapshot["groups"]
        if len(groups) == 1 and groups[0].get("group_state", groups[0].get("state")) == "Empty":
            return
        time.sleep(0.5)
    raise AssertionError("group did not settle to Empty")


async def test_empty_group_shape_and_retained_offsets_pass(stack: R5Stack) -> None:
    """空成员组的实际返回结构与状态（§6.1）；带保留位点的空组可通过。"""
    from aiokafka import AIOKafkaProducer

    topic = f"adm-{uuid4().hex[:8]}"
    group = f"grp-{uuid4().hex[:8]}"
    producer = AIOKafkaProducer(bootstrap_servers=stack.kafka)
    await producer.start()
    try:
        await producer.send_and_wait(topic, b"r0", partition=0)
        await producer.send_and_wait(topic, b"r1", partition=0)
    finally:
        await producer.stop()
    await _commit_positions(stack.kafka, group, topic)
    await asyncio.to_thread(_wait_empty, stack.kafka, group)

    snapshot = await _group_snapshot(stack.kafka, group)
    assert len(snapshot["groups"]) == 1
    entry = snapshot["groups"][0]
    # 实际契约结构核实（§6.1/§6 重点）。
    assert entry.get("error_code") == 0
    assert entry.get("group_id", entry.get("group")) == group
    assert entry.get("group_state", entry.get("state")) == "Empty"
    assert entry.get("members") == []
    await require_empty_kafka_group(stack.kafka, group)


async def test_active_consumer_is_rejected(stack: R5Stack) -> None:
    """有活动 Consumer 时必须拒绝（§6.2）。"""
    from aiokafka import AIOKafkaConsumer

    topic = f"adm-{uuid4().hex[:8]}"
    group = f"grp-{uuid4().hex[:8]}"
    consumer = AIOKafkaConsumer(topic, bootstrap_servers=stack.kafka, group_id=group)
    await consumer.start()
    try:
        with pytest.raises(RecoveryPreflightError, match="remains active"):
            await require_empty_kafka_group(stack.kafka, group)
    finally:
        await consumer.stop()


async def test_unknown_group_is_rejected_as_ambiguous(stack: R5Stack) -> None:
    """未知/不存在组的管理返回必须 fail-closed（§6.6）。"""
    group = f"grp-never-{uuid4().hex[:8]}"
    with pytest.raises(RecoveryPreflightError, match="ambiguous|remains active"):
        await require_empty_kafka_group(stack.kafka, group)


async def test_rebalance_states_are_rejected_not_misjudged_safe(
    stack: R5Stack,
) -> None:
    """Rebalance 期间任何非 Empty 状态一律拒绝，不得误判安全（§6.3/§6.5）。"""
    from aiokafka import AIOKafkaConsumer

    topic = f"adm-{uuid4().hex[:8]}"
    group = f"grp-{uuid4().hex[:8]}"
    first = AIOKafkaConsumer(topic, bootstrap_servers=stack.kafka, group_id=group)
    await first.start()
    rejections = 0
    observed_states: set[str] = set()
    try:
        # 触发再平衡：第二个成员加入并轮询检查。
        second = AIOKafkaConsumer(topic, bootstrap_servers=stack.kafka, group_id=group)
        await second.start()
        try:
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                snapshot = await _group_snapshot(stack.kafka, group)
                for entry in snapshot["groups"]:
                    state = str(entry.get("group_state", entry.get("state")))
                    observed_states.add(state)
                try:
                    await require_empty_kafka_group(stack.kafka, group)
                except RecoveryPreflightError:
                    rejections += 1
                await asyncio.sleep(0.1)
        finally:
            await second.stop()
    finally:
        await first.stop()
    assert rejections > 0, "活动/再平衡状态必须被拒绝"
    assert "Empty" not in observed_states, "双成员期间不得观察到 Empty"


async def test_check_has_no_commit_seek_or_membership_side_effects(
    stack: R5Stack,
) -> None:
    """所有检查不得产生 Commit/Seek/新业务消费（§6.9）。"""
    topic = f"adm-{uuid4().hex[:8]}"
    group = f"grp-{uuid4().hex[:8]}"
    await _commit_positions(stack.kafka, group, topic)
    await asyncio.to_thread(_wait_empty, stack.kafka, group)
    from aiokafka import AIOKafkaConsumer, TopicPartition

    before = AIOKafkaConsumer(
        bootstrap_servers=stack.kafka, group_id=group, enable_auto_commit=False
    )
    await before.start()
    try:
        committed_before = await before.committed(TopicPartition(topic, 0))
    finally:
        await before.stop()
    await require_empty_kafka_group(stack.kafka, group)
    snapshot = await _group_snapshot(stack.kafka, group)
    assert snapshot["groups"][0].get("members") == []
    after = AIOKafkaConsumer(
        bootstrap_servers=stack.kafka, group_id=group, enable_auto_commit=False
    )
    await after.start()
    try:
        committed_after = await after.committed(TopicPartition(topic, 0))
    finally:
        await after.stop()
    assert committed_after == committed_before, "检查不得移动任何 Group 位点"


async def test_rejoined_old_owner_is_caught_by_the_second_check(
    stack: R5Stack,
) -> None:
    """撤销后旧成员重入竞态：二次检查必须重新拒绝（§6.7）。"""
    from aiokafka import AIOKafkaConsumer

    topic = f"adm-{uuid4().hex[:8]}"
    group = f"grp-{uuid4().hex[:8]}"
    await _commit_positions(stack.kafka, group, topic)
    await asyncio.to_thread(_wait_empty, stack.kafka, group)
    await require_empty_kafka_group(stack.kafka, group)
    old_owner = AIOKafkaConsumer(topic, bootstrap_servers=stack.kafka, group_id=group)
    await old_owner.start()
    try:
        with pytest.raises(RecoveryPreflightError, match="remains active"):
            await require_empty_kafka_group(stack.kafka, group)
    finally:
        await old_owner.stop()


def test_empty_group_is_not_a_tdengine_writer_fence(
    pair: tuple[_Node, _Node],
) -> None:
    """反例（§6.8）：空 Group 通过后旧进程仍能写 TDengine——非物理围栏。"""
    source, _target = pair
    _create_history(source, rows=_BASE_ROWS)
    # “旧 Owner”在空组判定后依旧可写源端 TDengine。
    _sql(
        source,
        f"INSERT INTO {_QUALIFIED} VALUES ('2026-12-09 00:00:00.500000', 6.5, 'q6')",
    )
    rows = _rows(source, f"SELECT COUNT(*) FROM {_QUALIFIED}")
    assert rows[0][0] == len(_BASE_ROWS) + 1, "写入必须真实成功，证明围栏不存在"


# ---------------------------------------------------------------------------
# FINDING 回归：CLI 凭据换行拒绝
# ---------------------------------------------------------------------------


def test_cli_rejects_newline_credentials(tmp_path: Path) -> None:
    """凭据含真实换行必须拒绝（修复前该守卫为死路径）。"""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "storage_service.infrastructure.instance_recovery_admission",
            "--stage-root",
            str(tmp_path / "stage"),
            "--ledger",
            str(tmp_path / "ledger"),
            "--checkpoint",
            str(tmp_path / "c.json"),
            "--group-id",
            "g",
            "--kafka-bootstrap",
            "127.0.0.1:1",
            "--farm",
            f"{_FARM}={tmp_path}",
            "--source-host",
            "127.0.0.1",
            "--source-port",
            "1",
            "--target-host",
            "127.0.0.1",
            "--target-port",
            "2",
            "--tdengine-user",
            "root",
            "--secret-env",
            "ADM_TEST_SECRET",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "ADM_TEST_SECRET": "bad\nsecret"},
    )
    assert result.returncode == 2
    assert "credentials are unavailable" in result.stderr


async def test_real_kafka_broker_exposes_stable_cluster_identity(stack: R5Stack) -> None:
    """Actual Broker metadata, not a Bootstrap hostname, supplies cluster identity."""
    from storage_service.infrastructure.kafka_cluster_identity import (
        describe_kafka_cluster,
        verify_kafka_bootstrap_cluster,
    )

    observed = await describe_kafka_cluster(stack.kafka)
    assert observed == await verify_kafka_bootstrap_cluster([stack.kafka])
    assert len(observed) >= 8


async def test_disjoint_bootstrap_aliases_are_one_real_kafka_cluster(stack: R5Stack) -> None:
    """Independent endpoint spellings cannot masquerade as different physical clusters."""
    from storage_service.infrastructure.kafka_cluster_identity import (
        describe_kafka_cluster,
        verify_kafka_bootstrap_cluster,
    )

    original = stack.kafka
    if not original.startswith("127.0.0.1:"):
        pytest.skip("NOT_RUN: test requires the isolated loopback Kafka port")
    alias = "localhost:" + original.rsplit(":", 1)[-1]
    observed = await verify_kafka_bootstrap_cluster([original, alias])
    assert observed == await describe_kafka_cluster(original)
    assert observed == await describe_kafka_cluster(alias)


def test_tdengine_old_writer_revocation_is_physically_enforced(
    pair: tuple[_Node, _Node],
) -> None:
    """Real TDengine must reject writes by both existing and reconnecting old credentials."""
    import taosws

    from deployment.infrastructure.tdengine_owner_fence import (
        revoke_tdengine_old_writer,
    )

    node, _ = pair
    database = "ads_fence_probe"
    admin = _connect(node)
    old_password = "WindhubProbe2026"
    old_writer = "old_writer"
    old_connection: Any = None
    try:
        admin.execute(f"CREATE DATABASE IF NOT EXISTS {database}")
        admin.execute(
            f"CREATE TABLE IF NOT EXISTS {database}.probe (ts TIMESTAMP, value INT)"
        )
        admin.execute(f"CREATE USER {old_writer} PASS '{old_password}'")
        admin.execute(f"GRANT WRITE ON {database}.* TO {old_writer}")
        old_connection = taosws.connect(
            user=old_writer,
            password=old_password,
            host=node.host,
            port=node.port,
            read_timeout="5s",
        )
        old_connection.execute(
            f"INSERT INTO {database}.probe VALUES ('2026-12-10 01:00:00.000', 1)"
        )
        result = revoke_tdengine_old_writer(
            admin,
            old_user=old_writer,
            new_user="new_writer",
            databases=(database,),
        )
        assert result.activation_authorized is False
        assert result.old_sessions_remaining == 0
        # A stale connection must not bypass revoked privileges.
        with pytest.raises(taosws.Error):
            old_connection.execute(
                f"INSERT INTO {database}.probe VALUES ('2026-12-10 01:00:00.001', 2)"
            )
        with pytest.raises(taosws.Error):
            new_connection = taosws.connect(
                user=old_writer,
                password=old_password,
                host=node.host,
                port=node.port,
                read_timeout="5s",
            )
            try:
                new_connection.execute(
                    f"INSERT INTO {database}.probe VALUES ('2026-12-10 01:00:00.002', 3)"
                )
            finally:
                new_connection.close()
        assert len(list(admin.query(f"SELECT * FROM {database}.probe"))) == 1
    finally:
        if old_connection is not None:
            try:
                old_connection.close()
            except taosws.Error:
                pass
        admin.close()
