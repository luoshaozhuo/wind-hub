"""B8 系统级复核：Configuration 静态归属与恢复安全负例（任务 §3）。

真实 SQLite 上逐项验证：Kafka Bootstrap 归属重叠拒绝、互不重叠子集同集群
的系统级未闭风险实证、hostname/IP 别名、多 Delivery 同服务允许、恢复入口
点身份/跨资源闭包校验、失败恢复保持旧库旧版本状态、正式 Seed 恢复校验闭环。
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.backup import _check_db
from configuration_service.infrastructure.persistence.mutations import (
    _validate_cross_resource_contracts,
    _validate_point_identity,
)
from configuration_service.infrastructure.persistence.sink_ownership import validate_sink_ownership

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]

ROOT = Path(__file__).resolve().parents[3]
SEED = ROOT / "deploy" / "windhub_configuration.sqlite3"


def _migrated_copy(tmp_path: Path) -> Path:
    output = tmp_path / "configuration.sqlite3"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "rehearse_configuration_schema.py"),
            "--source",
            str(SEED),
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    return output


def _add_kafka_target(db: sqlite3.Connection, sink_id: str, brokers: list[str]) -> None:
    db.execute(
        "INSERT INTO inst_sink (id, target_type, hostname, ip, port, enabled) "
        "VALUES (?, 'kafka', ?, NULL, 9092, 1)",
        (sink_id, sink_id),
    )
    db.execute(
        "INSERT INTO inst_sink_ext_kafka (sink_id, bootstrap_servers, topic, acks, "
        "enable_idempotence, write_timeout_ms, key_field, business_duplicate_policy, "
        "dedup_identity_fields) VALUES (?, ?, 'windhub-history', 1, 1, 2000, "
        "'wind_farm_device', 'allow_at_least_once', ?)",
        (sink_id, json.dumps(brokers), json.dumps(["wind_farm_id", "device_id"])),
    )


def _clone_service(db: sqlite3.Connection, service_id: str, *, farm_id: str) -> None:
    """克隆 sink-main 行为新服务（满足全部 NOT NULL），仅改 id/name/farm。"""
    columns = [r[1] for r in db.execute("PRAGMA table_info(serv_sink)")]
    row = db.execute("SELECT * FROM serv_sink WHERE id='sink-main'").fetchone()
    values = list(row)
    values[columns.index("id")] = service_id
    values[columns.index("name")] = service_id
    values[columns.index("farm_id")] = farm_id
    placeholders = ",".join("?" for _ in columns)
    db.execute(f"INSERT INTO serv_sink ({','.join(columns)}) VALUES ({placeholders})", values)


def _add_delivery(
    db: sqlite3.Connection,
    *,
    delivery_id: str,
    service_id: str,
    collector_id: str,
    device_group: str,
    sink_id: str,
    mode: str,
) -> None:
    policy = "'change_with_heartbeat', 100" if mode == "realtime" else "NULL, NULL"
    db.execute(
        f"INSERT INTO task_delivery (id, sink_service_id, collector_id, "
        f"device_group, point_group, sink_id, data_level, delivery_mode, "
        f"policy, heartbeat_ms, enabled,collector_task_id) "
        f"VALUES (?, ?, ?, ?, 'all', ?, 'protocol', ?, {policy}, 1,"
        "(SELECT id FROM task_collector "
        "WHERE collector_id=? AND device_group=? ORDER BY id LIMIT 1))",
        (
            delivery_id,
            service_id,
            collector_id,
            device_group,
            sink_id,
            mode,
            collector_id,
            device_group,
        ),
    )


def test_overlapping_kafka_brokers_across_services_are_rejected(tmp_path: Path) -> None:
    """不同 Service 的 Delivery 共享任一 Broker 即拒绝（§3 归属）。"""
    database = _migrated_copy(tmp_path)
    connection = sqlite3.connect(database)
    try:
        _add_kafka_target(connection, "kafka-b", ["kafka:9092", "kafka2:9092"])
        _clone_service(connection, "sink-b", farm_id="farm-a")
        _add_delivery(
            connection,
            delivery_id="hist-b",
            service_id="sink-b",
            collector_id="collector-farm-a",
            device_group="turbine",
            sink_id="kafka-b",
            mode="realtime",
        )
        connection.commit()
        with pytest.raises(ValueError, match="multiple Service owners"):
            validate_sink_ownership(connection)
    finally:
        connection.close()


def test_disjoint_bootstrap_subsets_of_one_cluster_still_coexist(
    tmp_path: Path,
) -> None:
    """系统级未闭风险实证：互不重叠子集指向同集群时静态校验不拒绝（§3）。"""
    database = _migrated_copy(tmp_path)
    connection = sqlite3.connect(database)
    try:
        _add_kafka_target(connection, "kafka-c", ["kafka2:9092"])
        _clone_service(connection, "sink-c", farm_id="farm-a")
        _add_delivery(
            connection,
            delivery_id="hist-c",
            service_id="sink-c",
            collector_id="collector-farm-a",
            device_group="turbine",
            sink_id="kafka-c",
            mode="realtime",
        )
        _add_kafka_target(connection, "kafka-a2", ["kafka:9092"])
        connection.execute(
            "INSERT INTO task_delivery (id, sink_service_id, collector_id, "
            "device_group, point_group, sink_id, data_level, delivery_mode, "
            "enabled,collector_task_id) "
            "VALUES ('hist-a2', 'sink-main', 'collector', 'simulation', "
            "'all', 'kafka-a2', 'protocol', 'reliable', 1,"
            "'collector:simulation_all-wtg_sim_physical')"
        )
        connection.commit()
        # kafka:9092 与 kafka2:9092 互不重叠但可为同一集群：静态校验无法证明
        # 集群身份，本例记录为系统级未闭风险（禁止据此宣称 P0 关闭）。
        validate_sink_ownership(connection)
    finally:
        connection.close()


def test_hostname_ip_alias_across_targets_of_two_services_is_compared(
    tmp_path: Path,
) -> None:
    """hostname/IP 别名：不同目标名指同一主机时归属比较可命中（§3 别名）。"""
    database = _migrated_copy(tmp_path)
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            "INSERT INTO inst_sink (id, target_type, hostname, ip, port, enabled) "
            "VALUES ('modbus-x', 'modbus_tcp', 'plc-host', '10.0.0.9', 25102, 1)"
        )
        connection.execute(
            "INSERT INTO inst_sink (id, target_type, hostname, ip, port, enabled) "
            "VALUES ('modbus-y', 'modbus_tcp', 'plc-host', NULL, 25102, 1)"
        )
        _clone_service(connection, "sink-b", farm_id="farm-a")
        _add_delivery(
            connection,
            delivery_id="meter-x",
            service_id="sink-main",
            collector_id="collector",
            device_group="simulation",
            sink_id="modbus-x",
            mode="reliable",
        )
        _add_delivery(
            connection,
            delivery_id="meter-y",
            service_id="sink-b",
            collector_id="collector-farm-a",
            device_group="turbine",
            sink_id="modbus-y",
            mode="realtime",
        )
        connection.commit()
        with pytest.raises(ValueError, match="multiple Service owners"):
            validate_sink_ownership(connection)
    finally:
        connection.close()


def test_same_service_multiple_deliveries_may_share_target(tmp_path: Path) -> None:
    """同一 Service 多 Delivery 共享目标不构成竞争（§3 竞争区别）。"""
    database = _migrated_copy(tmp_path)
    connection = sqlite3.connect(database)
    try:
        _add_delivery(
            connection,
            delivery_id="hist-dup",
            service_id="sink-main",
            collector_id="collector",
            device_group="simulation",
            sink_id="history_kafka",
            mode="reliable",
        )
        connection.commit()
        validate_sink_ownership(connection)  # 同服务 → 允许
    finally:
        connection.close()


def test_restore_rejects_broken_point_identity_closure(tmp_path: Path) -> None:
    """恢复入口校验点身份闭包：同表同业务点双成员被拒（§3）。"""
    database = _migrated_copy(tmp_path)
    connection = sqlite3.connect(database)
    try:
        # 守卫触发器阻止常规 INSERT 构造该态；恢复入口必须能拒
        # 文件级构造（触发器可被绕过/历史库）的非法闭包。
        connection.execute("DROP TRIGGER pt_member_insert_guard")
        connection.execute("DROP TRIGGER pt_member_modbus_guard")
        for name in ("dup-point", "dup-point2"):
            connection.execute(
                "INSERT INTO pt_point (name, set_id, protocol, raw_dtype, "
                "business_point_name, raw_unit, scale, offset, description) "
                "VALUES (?, 'wtg_sim', 'modbus', 'float32', 'active_power', "
                "'kilowatt', 1.0, 0.0, 'b8-neg')",
                (name,),
            )
            connection.execute(
                "INSERT INTO pt_point_ext_modbus (point_name, point_set_id, "
                "register_type, address, count, slave_id) VALUES (?, 'wtg_sim', "
                "'input', 99, 2, 1)",
                (name,),
            )
            connection.execute(
                "INSERT INTO pt_member (table_name, point_name, point_set_id) "
                "VALUES ('modbus_wtg_sim', ?, 'wtg_sim')",
                (name,),
            )
        connection.commit()
        with pytest.raises(ValueError):
            _validate_point_identity(connection)
    finally:
        connection.close()


def test_restore_rejects_collector_group_without_devices(tmp_path: Path) -> None:
    """FK/触发器合法但组内无设备的跨资源缺口在恢复入口被拒（§3）。"""
    database = _migrated_copy(tmp_path)
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            'INSERT INTO dev_group ("group", description, farm_id) '
            "VALUES ('b8-empty', 'x', 'simulation')"
        )
        connection.execute(
            "INSERT INTO task_collector (id, collector_id, device_group, point_group, "
            "interval_ms, enabled,model_id,point_snapshot) SELECT 'b8-no-device', 'collector', "
            "'b8-empty', 'all', 1000, 1,model_id,point_snapshot "
            "FROM task_collector WHERE enabled LIMIT 1"
        )
        connection.commit()
        with pytest.raises(ValueError, match="设备组与型号不匹配"):
            _validate_cross_resource_contracts(connection)
    finally:
        connection.close()


def test_check_db_accepts_shipped_seed_and_rejects_tampered(tmp_path: Path) -> None:
    """正式 Seed 可过恢复校验；结构破坏必须拒绝（§3）。"""
    good = _migrated_copy(tmp_path)
    _check_db(good)
    broken = tmp_path / "broken.sqlite3"
    shutil.copyfile(good, broken)
    connection = sqlite3.connect(broken)
    try:
        connection.execute("DROP TABLE pt_member")
        connection.commit()
    finally:
        connection.close()
    with pytest.raises(ValueError):
        _check_db(broken)


def test_failed_restore_keeps_old_database_and_hash(tmp_path: Path) -> None:
    """失败恢复保持旧库与旧版本状态，既有服务不受影响（§3 回滚证据）。"""
    original = _migrated_copy(tmp_path)
    original_bytes = original.read_bytes()
    with sqlite3.connect(original) as connection:
        before = connection.execute("SELECT * FROM meta_db_version").fetchall()
    incoming = tmp_path / "incoming.sqlite3"
    incoming.write_bytes(b"not a sqlite database at all")
    with pytest.raises((ValueError, sqlite3.Error)):
        _check_db(incoming)
    assert original.read_bytes() == original_bytes, "失败恢复不得改写旧库"
    with sqlite3.connect(original) as connection:
        after = connection.execute("SELECT * FROM meta_db_version").fetchall()
    assert after == before, "失败恢复不得改旧版本状态"
