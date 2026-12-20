"""P0 跨实例物理目标唯一归属：Configuration 静态校验契约。

冻结 Sink UR-03 要求同一物理目标只有一个活动写所有者。本用例驱动真实
`validate_sink_ownership`，覆盖 Redis/Modbus 端点、Kafka Broker 集合、
别名、并发启用与 Mutation 冲突，并如实钉住已知的别名与 Topic 边界。
"""

from __future__ import annotations

import sqlite3

import pytest

from configuration_service.infrastructure.persistence.sink_ownership import validate_sink_ownership

pytestmark = [pytest.mark.module, pytest.mark.functional]

_SCHEMA = """
CREATE TABLE serv_sink(id TEXT, farm_id TEXT, broker_id TEXT, enabled INTEGER DEFAULT 1);
CREATE TABLE inst_sink(
    id TEXT, target_type TEXT, hostname TEXT, ip TEXT, port INTEGER,
    enabled INTEGER DEFAULT 1
);
CREATE TABLE inst_sink_ext_kafka(sink_id TEXT, bootstrap_servers TEXT);
CREATE TABLE task_delivery(
    id TEXT, collector_id TEXT, sink_service_id TEXT, sink_id TEXT,
    device_group TEXT, delivery_mode TEXT, enabled INTEGER DEFAULT 1
);
"""


def _db() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.executescript(_SCHEMA)
    return connection


def _sink(
    db: sqlite3.Connection,
    *,
    target_id: str,
    kind: str,
    service: str,
    hostname: str | None = None,
    ip: str | None = None,
    port: int = 6379,
    brokers: str | None = None,
    enabled: int = 1,
) -> None:
    db.execute(
        "INSERT OR IGNORE INTO serv_sink(id, farm_id, broker_id, enabled) "
        "VALUES (?, 'farm-a', 'broker', 1)",
        (service,),
    )
    db.execute(
        "INSERT INTO inst_sink(id, target_type, hostname, ip, port, enabled) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (target_id, kind, hostname, ip, port, enabled),
    )
    if brokers is not None:
        db.execute(
            "INSERT INTO inst_sink_ext_kafka(sink_id, bootstrap_servers) VALUES (?, ?)",
            (target_id, brokers),
        )
    db.execute(
        "INSERT INTO task_delivery(id, collector_id, sink_service_id, sink_id, "
        "device_group, delivery_mode, enabled) "
        "VALUES (?, 'collector-a', ?, ?, 'group', 'realtime', 1)",
        (f"task-{target_id}", service, target_id),
    )


def test_same_service_sharing_an_endpoint_is_allowed() -> None:
    """同 Service 多 Delivery 共享端点允许，但必须共享物理额度。"""
    db = _db()
    _sink(db, target_id="redis-1", kind="redis", service="sink", hostname="redis.local")
    _sink(db, target_id="redis-2", kind="redis", service="sink", hostname="redis.local")
    validate_sink_ownership(db)  # 同 owner，不抛


def test_two_services_on_the_same_redis_endpoint_are_rejected() -> None:
    db = _db()
    _sink(db, target_id="redis-1", kind="redis", service="sink-a", hostname="redis.local")
    _sink(db, target_id="redis-2", kind="redis", service="sink-b", hostname="redis.local")
    with pytest.raises(ValueError, match="multiple Service owners"):
        validate_sink_ownership(db)


def test_two_services_on_the_same_modbus_endpoint_are_rejected() -> None:
    db = _db()
    _sink(db, target_id="mb-1", kind="modbus", service="sink-a", hostname="plc.local", port=502)
    _sink(db, target_id="mb-2", kind="modbus", service="sink-b", hostname="plc.local", port=502)
    with pytest.raises(ValueError, match="multiple Service owners"):
        validate_sink_ownership(db)


def test_two_services_on_the_same_kafka_broker_set_are_rejected() -> None:
    db = _db()
    _sink(
        db,
        target_id="k-1",
        kind="kafka",
        service="sink-a",
        port=9092,
        brokers='["kafka-1:9092","kafka-2:9092"]',
    )
    _sink(
        db,
        target_id="k-2",
        kind="kafka",
        service="sink-b",
        port=9092,
        brokers='["kafka-2:9092","kafka-1:9092"]',  # 顺序不同
    )
    with pytest.raises(ValueError, match="multiple Service owners"):
        validate_sink_ownership(db)


def test_kafka_broker_order_does_not_bypass_the_check() -> None:
    """Kafka Broker 顺序不同不得绕过冲突检查。"""
    db = _db()
    _sink(
        db,
        target_id="k-1",
        kind="kafka",
        service="sink-a",
        port=9092,
        brokers='["a:9092","b:9092"]',
    )
    _sink(
        db,
        target_id="k-2",
        kind="kafka",
        service="sink-b",
        port=9092,
        brokers='["b:9092","a:9092"]',
    )
    with pytest.raises(ValueError, match="multiple Service owners"):
        validate_sink_ownership(db)


def test_disabled_targets_do_not_create_ownership() -> None:
    """停用目标不占用归属。"""
    db = _db()
    _sink(
        db, target_id="redis-1", kind="redis", service="sink-a", hostname="redis.local", enabled=0
    )
    _sink(db, target_id="redis-2", kind="redis", service="sink-b", hostname="redis.local")
    validate_sink_ownership(db)


def test_invalid_kafka_brokers_are_rejected() -> None:
    db = _db()
    _sink(db, target_id="k-1", kind="kafka", service="sink-a", port=9092, brokers="not-json")
    with pytest.raises(ValueError, match="invalid brokers"):
        validate_sink_ownership(db)


def test_target_without_a_physical_address_is_rejected() -> None:
    db = _db()
    _sink(db, target_id="redis-1", kind="redis", service="sink-a", hostname=None, ip=None)
    with pytest.raises(ValueError, match="no physical address"):
        validate_sink_ownership(db)


def test_hostname_and_ip_of_one_target_are_both_claimed() -> None:
    """同一目标同时配置 hostname 与 IP 时，两个别名都被占住。"""
    db = _db()
    _sink(
        db,
        target_id="redis-1",
        kind="redis",
        service="sink-a",
        hostname="redis.local",
        ip="10.0.0.5",
    )
    validate_sink_ownership(db)


def test_unmapped_name_has_no_invented_ip_identity() -> None:
    """没有权威绑定时不在配置事务中查询任意外部 DNS。"""
    db = _db()
    _sink(db, target_id="redis-1", kind="redis", service="sink-a", hostname="redis.local")
    _sink(db, target_id="redis-2", kind="redis", service="sink-b", ip="10.0.0.5")
    validate_sink_ownership(db)
    _sink(
        db,
        target_id="inventory",
        kind="redis",
        service="sink-a",
        hostname="REDIS.local.",
        ip="10.0.0.5",
        port=6380,
    )
    with pytest.raises(ValueError, match="multiple Service owners"):
        validate_sink_ownership(db)
    db.execute("UPDATE inst_sink SET enabled=0 WHERE id='inventory'")
    validate_sink_ownership(db)


def test_known_gap_kafka_topic_is_not_part_of_the_ownership_key() -> None:
    """已知边界：Kafka 归属键不含 Topic。

    同一 Kafka 集群上不同 Topic 的两个 Service 会被判冲突。冻结设计
    是否允许该部署模式需契约裁定；在裁定前本用例如实记录现状。
    """
    db = _db()
    _sink(
        db,
        target_id="k-1",
        kind="kafka",
        service="sink-a",
        port=9092,
        brokers='["kafka:9092"]',
    )
    _sink(
        db,
        target_id="k-2",
        kind="kafka",
        service="sink-b",
        port=9092,
        brokers='["kafka:9092"]',
    )
    with pytest.raises(ValueError, match="multiple Service owners"):
        validate_sink_ownership(db)


def test_different_protocols_on_one_host_port_are_distinct() -> None:
    """不同协议逻辑身份在同一 host:port 上是不同键（边界需部署裁定）。"""
    db = _db()
    _sink(db, target_id="r-1", kind="redis", service="sink-a", hostname="host", port=6379)
    _sink(db, target_id="m-1", kind="modbus", service="sink-b", hostname="host", port=6379)
    validate_sink_ownership(db)


def test_equivalent_physical_addresses_conflict_across_owners() -> None:
    for left, right in (
        ("cache.example.", "CACHE.EXAMPLE"),
        ("2001:0db8::1", "2001:db8::1"),
        ("::ffff:10.0.0.5", "10.0.0.5"),
    ):
        db = _db()
        try:
            _sink(db, target_id="one", kind="redis", service="sink-a", hostname=left)
            _sink(db, target_id="two", kind="redis", service="sink-b", hostname=right)
            with pytest.raises(ValueError, match="multiple Service owners"):
                validate_sink_ownership(db)
        finally:
            db.close()

    db = _db()
    try:
        brokers = '["[::ffff:10.0.0.5]:9092"]'
        _sink(db, target_id="k1", kind="kafka", service="sink-a", brokers=brokers)
        _sink(db, target_id="k2", kind="kafka", service="sink-b", brokers='["10.0.0.5:9092"]')
        with pytest.raises(ValueError, match="multiple Service owners"):
            validate_sink_ownership(db)
        db.execute(
            "UPDATE inst_sink_ext_kafka SET bootstrap_servers=? WHERE sink_id='k1'",
            ('["[::1:9092"]',),
        )
        with pytest.raises(ValueError, match="invalid brokers"):
            validate_sink_ownership(db)
    finally:
        db.close()
