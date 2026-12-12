"""P1-A 独立复测：Storage 联合恢复预检离线证据核验（任务 §3/§4）。

对新增 instance_recovery_preflight 逐项独立裁决：Checkpoint 载荷形状与
Offset 边界、批准 Consumer Group 一致性、重复/缺失 Partition、Blocked
前缀不得越过、身份预约不得越出日志尾、Farm 范围与账本闭包一致、历史
绑定/物理 Schema/语义 Pin 三方一致、工件 Hash/路径校验、失败路径闭合，
并强制断言 PREFLIGHT_ONLY 结果不得被当作恢复成功。

真实 Kafka/TDengine 证据见 test_instance_recovery_preflight_real.py。
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from storage_service.domain.wide_schema import WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import (
    MetadataStore,
)
from storage_service.infrastructure.instance_ledger_backup import (
    backup_instance_ledger,
)
from storage_service.infrastructure.instance_recovery_preflight import (
    KafkaPartitionEvidence,
    RecoveryPreflightError,
    verify_recovery_set,
    write_kafka_checkpoint,
)

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]

_TOPIC = "windhub-history"
_GROUP = "windhub-storage-recovery"
_FARM_A = "farm-a"
_FARM_B = "farm-b"
_DEVICE_A = "wtg-a01"
_DEVICE_B = "wtg-b01"


def _baseline_witnesses() -> list[tuple[str, bytes, str, int, int]]:
    """默认 Checkpoint 三个分区的预约证据基线。"""
    return [(_record(f"id-{index}"), b"payload", _TOPIC, 0, index) for index in range(5)] + [
        (_record("id-p1-3"), b"payload", _TOPIC, 1, 3),
        (_record("id-p2-1"), b"payload", _TOPIC, 2, 1),
    ]


def _record(label: str) -> str:
    return "rec_" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def _point_table_id(label: str) -> str:
    return "pt_" + hashlib.sha256(("pt:" + label).encode("utf-8")).hexdigest()


def _device_config_id(label: str) -> str:
    return "dev_" + hashlib.sha256(("dev:" + label).encode("utf-8")).hexdigest()


def _identity_json(label: str) -> str:
    return json.dumps([label, "stable-1", "table-1", "wh-x", "tb-x", "v1"], separators=(",", ":"))


def _object_row(database: str, label: str) -> tuple[str, str, str, str, str]:
    """(name, full_sha256, identity_json, schema_fingerprint, table_name)。"""
    identity = _identity_json(label)
    table_name = f"tb_{label}_0123456789abcdef"
    return (
        f"{database}.{table_name}",
        hashlib.sha256(identity.encode("utf-8")).hexdigest(),
        identity,
        "f" * 64,
        table_name,
    )


def _object_triple(row: tuple[str, str, str, str, str]) -> tuple[str, str, str]:
    return row[0], row[1], row[2]


def _populate(
    store: MetadataStore,
    *,
    farms: dict[str, tuple[str, str]] | None = None,
    objects: dict[str, list[tuple[str, str, str, str, str]]] | None = None,
    identities: list[tuple[str, bytes, str, int, int]] | None = None,
    blocked: tuple[str, int, int, str, bytes] | None = None,
    unconfirmed: bool = False,
    retries: int = 0,
) -> None:
    """按生产写入路径填账本七表（storage_objects/绑定/语义钉为夹具行）。"""
    farms = farms if farms is not None else {_FARM_A: (_DEVICE_A, "a")}
    objects = objects if objects is not None else {}
    if identities is None:
        identities = [(_record(f"id-{index}"), b"payload", _TOPIC, 0, index) for index in range(5)]
        identities += [
            (_record("id-p1-3"), b"payload", _TOPIC, 1, 3),
            (_record("id-p2-1"), b"payload", _TOPIC, 2, 1),
        ]
    if identities:
        assert store.reserve_kafka_records(identities) is None
    if blocked is not None:
        store.block_partition(*blocked)
    for index in range(retries):
        store.request_partition_retry(
            request_id=f"retry-{index}", topic=_TOPIC, partition=2, expected_offset=4
        )
    connection = store._db()
    for farm, (device, label) in farms.items():
        connection.execute(
            "INSERT INTO device_binding_pins VALUES (?,?,?,?)",
            (farm, device, _device_config_id(label), _point_table_id(label)),
        )
        connection.execute(
            "INSERT INTO semantic_pins VALUES (?,?)",
            (_point_table_id(label), _point_table_id(label)[3:]),
        )
    for database, rows in objects.items():
        for name, digest, identity, fingerprint, table_name in rows:
            connection.execute(
                "INSERT INTO storage_objects VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    name,
                    digest,
                    identity,
                    fingerprint,
                    "h" * 64,
                    database,
                    "stable-1",
                    table_name,
                    "c" * 64,
                    "2026-12-09T00:00:00Z",
                    "CREATING" if unconfirmed else "READY",
                ),
            )


def _ledger_artifact(
    tmp_path: Path,
    *,
    farms: dict[str, tuple[str, str]] | None = None,
    objects: dict[str, list[tuple[str, str, str, str, str]]] | None = None,
    identities: list[tuple[str, bytes, str, int, int]] | None = None,
    blocked: tuple[str, int, int, str, bytes] | None = None,
    unconfirmed: bool = False,
    retries: int = 0,
) -> Path:
    source = tmp_path / f"metadata-{uuid4().hex[:8]}.sqlite3"
    with MetadataStore(source) as store:
        _populate(
            store,
            farms=farms,
            objects=objects,
            identities=identities,
            blocked=blocked,
            unconfirmed=unconfirmed,
            retries=retries,
        )
    root = tmp_path / "root-ledger"
    root.mkdir(exist_ok=True)
    destination = root / f"artifact-{uuid4().hex[:8]}"
    backup_instance_ledger(source, destination)
    return destination


def _write_farm_archive(
    directory: Path,
    *,
    database: str,
    bindings: list[tuple[str, str, str, str]],
    pins: dict[str, str],
    objects: list[tuple[str, str, str]],
    payload: bytes = b"taosdump-avro-fixture-payload",
    extra_payload: bytes = b"schema-fixture",
) -> Path:
    """按生产 manifest 结构构造 Farm 工件（自含 Hash、文件闭包一致）。"""
    directory.mkdir(mode=0o700)
    data_dir = directory / "data"
    data_dir.mkdir()
    (data_dir / "dump-0.avro").write_bytes(payload)
    (data_dir / "schema-0.sql").write_bytes(extra_payload)
    archive_dir = directory / "semantic-bindings"
    archive_dir.mkdir(mode=0o700)
    archives: dict[str, str] = {}
    for _, _, config_id, _ in bindings:
        content = f"binding:{config_id}".encode()
        binding_file = archive_dir / f"{config_id}.binding"
        binding_file.write_bytes(content)
        os.chmod(binding_file, 0o600)
        archives[config_id] = hashlib.sha256(content).hexdigest()
    entries: list[list[Any]] = []
    total = 0
    for candidate in sorted(directory.rglob("*")):
        if candidate.is_file():
            data = candidate.read_bytes()
            entries.append(
                [
                    candidate.relative_to(directory).as_posix(),
                    len(data),
                    hashlib.sha256(data).hexdigest(),
                ]
            )
            total += len(data)
    manifest: dict[str, Any] = {
        "manifest_schema_version": 1,
        "database": database,
        "files": entries,
        "total_bytes": total,
        "historical_configuration": {
            "device_bindings": [list(item) for item in bindings],
            "semantic_pins": dict(pins),
            "archive_sha256": archives,
            "database_ddl": f"CREATE DATABASE IF NOT EXISTS {database} VGROUPS 4",
        },
        "wide_schema_ownership": [
            {
                "name": name,
                "full_sha256": digest,
                "schema_fingerprint": "f" * 64,
                "identity_json": identity,
            }
            for name, digest, identity in objects
        ],
    }
    manifest["sha256"] = hashlib.sha256(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    with (directory / "storage_manifest.json").open("x", encoding="utf-8") as stream:
        os.fchmod(stream.fileno(), 0o600)
        json.dump(manifest, stream, sort_keys=True, separators=(",", ":"))
    return directory


def _checkpoint_payload(
    *,
    group: str = _GROUP,
    partitions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if partitions is None:
        partitions = [
            {
                "topic": _TOPIC,
                "partition": 0,
                "beginning_offset": 0,
                "committed_next_offset": 5,
                "end_offset": 12,
            },
            {
                "topic": _TOPIC,
                "partition": 1,
                "beginning_offset": 0,
                "committed_next_offset": 4,
                "end_offset": 8,
            },
            {
                "topic": _TOPIC,
                "partition": 2,
                "beginning_offset": 0,
                "committed_next_offset": 2,
                "end_offset": 6,
            },
        ]
    return {"format": 1, "scope": "instance", "group_id": group, "partitions": partitions}


def _write_checkpoint(
    tmp_path: Path,
    payload: dict[str, Any] | None = None,
    *,
    name: str = "checkpoint.json",
) -> Path:
    path = tmp_path / name
    path.write_text(
        json.dumps(payload or _checkpoint_payload(), sort_keys=True, separators=(",", ":"))
    )
    return path


def _recovery_set(
    tmp_path: Path,
    *,
    farms: dict[str, tuple[str, str]] | None = None,
    objects: dict[str, list[tuple[str, str, str, str, str]]] | None = None,
    identities: list[tuple[str, bytes, str, int, int]] | None = None,
    blocked: tuple[str, int, int, str, bytes] | None = None,
    unconfirmed: bool = False,
    retries: int = 0,
    checkpoint: dict[str, Any] | None = None,
    expected_group: str = _GROUP,
    archive_tamper: str | None = None,
    ledger_tamper: str | None = None,
) -> dict[str, Any]:
    farms = farms if farms is not None else {_FARM_A: (_DEVICE_A, "a")}
    if objects is None:
        objects = {}
        for farm, (_device, label) in farms.items():
            database = WideSchema.database_name(farm)
            objects.setdefault(database, []).append(_object_row(database, label))
    ledger = _ledger_artifact(
        tmp_path,
        farms=farms,
        objects=objects,
        identities=identities,
        blocked=blocked,
        unconfirmed=unconfirmed,
        retries=retries,
    )
    if ledger_tamper == "hash":
        manifest_path = ledger / "instance_ledger_manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest))
    elif ledger_tamper == "permissions":
        os.chmod(ledger / "instance_ledger.sqlite3", 0o644)
    elif ledger_tamper == "extra-file":
        (ledger / "stray.txt").write_text("x")
    # 生产备份把全局语义 Pin 集写入每个 Farm 工件；夹具必须保持同构。
    global_pins: dict[str, str] = {}
    for _farm, (_device, label) in farms.items():
        global_pins[_point_table_id(label)] = _point_table_id(label)[3:]
    archives: dict[str, Path] = {}
    for farm, (device, label) in farms.items():
        database = WideSchema.database_name(farm)
        bindings = [(farm, device, _device_config_id(label), _point_table_id(label))]
        directory = tmp_path / f"archive-{farm}-{uuid4().hex[:8]}"
        _write_farm_archive(
            directory,
            database=database,
            bindings=bindings,
            pins=dict(global_pins),
            objects=[_object_triple(row) for row in objects.get(database, [])],
        )
        archives[farm] = directory
    if archive_tamper == "payload-tamper":
        target = next(iter(archives.values()))
        with (target / "data" / "dump-0.avro").open("r+b") as stream:
            stream.write(b"TAMPER")
    elif archive_tamper == "payload-missing":
        next(iter(archives.values())).joinpath("data", "dump-0.avro").unlink()
    elif archive_tamper == "stray-file":
        next(iter(archives.values())).joinpath("stray.bin").write_bytes(b"unlisted")
    elif archive_tamper == "manifest-missing":
        next(iter(archives.values())).joinpath("storage_manifest.json").unlink()
    elif archive_tamper == "manifest-truncated":
        target = next(iter(archives.values())) / "storage_manifest.json"
        text = target.read_text()
        target.write_text(text[: len(text) // 2])
    elif archive_tamper == "pins":
        target = next(iter(archives.values()))
        manifest_path = target / "storage_manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["historical_configuration"]["semantic_pins"] = {}
        manifest.pop("sha256")
        manifest["sha256"] = hashlib.sha256(
            json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
                "utf-8"
            )
        ).hexdigest()
        manifest_path.write_text(json.dumps(manifest, sort_keys=True, separators=(",", ":")))
    checkpoint_path = _write_checkpoint(tmp_path, checkpoint)
    return verify_recovery_set(
        instance_ledger=ledger,
        farm_archives=archives,
        kafka_checkpoint=checkpoint_path,
        expected_group_id=expected_group,
    )


def _assert_preflight_only(result: dict[str, Any]) -> None:
    """PREFLIGHT_ONLY 一律不得被读作恢复成功或恢复授权。"""
    assert result["result"] == "PREFLIGHT_ONLY"
    assert result["restoration_authorized"] is False
    assert set(result) == {
        "result",
        "restoration_authorized",
        "group_id",
        "instance_ledger_sha256",
        "kafka_checkpoint_sha256",
        "farms",
        "checked_partitions",
        "blocked_partitions",
    }


# ---------------------------------------------------------------------------
# 正常路径
# ---------------------------------------------------------------------------


def test_preflight_accepts_consistent_recovery_set_and_never_authorizes_restore(
    tmp_path: Path,
) -> None:
    """合法账本 + Farm 备份 + 稳定位点通过预检，但结果仅 PREFLIGHT_ONLY。"""
    result = _recovery_set(tmp_path, blocked=(_TOPIC, 0, 9, "TDENGINE_SCHEMA_CONFLICT", b"p"))
    _assert_preflight_only(result)
    assert result["group_id"] == _GROUP
    assert result["checked_partitions"] == 3
    assert result["blocked_partitions"] == 1
    assert len(result["instance_ledger_sha256"]) == 64
    assert set(result["farms"]) == {_FARM_A}


def test_preflight_accepts_multiple_farms_with_exact_scopes(tmp_path: Path) -> None:
    """多 Farm 各自账本范围与各自工件闭包一致时通过。"""
    farms = {_FARM_A: (_DEVICE_A, "a"), _FARM_B: (_DEVICE_B, "b")}
    result = _recovery_set(tmp_path, farms=farms)
    _assert_preflight_only(result)
    assert set(result["farms"]) == {_FARM_A, _FARM_B}


def test_blocked_boundary_committed_at_blocked_offset_is_allowed(tmp_path: Path) -> None:
    """committed == blocked_offset 表示被阻断记录尚未被越过，属合法边界。"""
    blocked = (_TOPIC, 0, 5, "TDENGINE_SCHEMA_CONFLICT", b"poison")
    checkpoint = _checkpoint_payload()
    checkpoint["partitions"][0]["committed_next_offset"] = 5
    result = _recovery_set(tmp_path, blocked=blocked, checkpoint=checkpoint)
    _assert_preflight_only(result)


def test_reservation_at_last_existing_offset_is_allowed(tmp_path: Path) -> None:
    """max_reserved == end_offset - 1 是合法尾界（记录确实存在）。"""
    identities = [(_record(f"edge-{i}"), b"p", _TOPIC, 0, i) for i in range(12)]
    identities.append((_record("edge-p1"), b"p", _TOPIC, 1, 3))
    identities.append((_record("edge-p2"), b"p", _TOPIC, 2, 1))
    checkpoint = _checkpoint_payload()
    checkpoint["partitions"][0].update(committed_next_offset=12, end_offset=12)
    result = _recovery_set(tmp_path, identities=identities, checkpoint=checkpoint)
    _assert_preflight_only(result)


# ---------------------------------------------------------------------------
# Kafka Checkpoint 载荷与边界（任务 §3：Topic/Partition/Offset 合法、重复拒绝）
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "mutation",
    [
        "missing-key",
        "extra-key",
        "bad-format",
        "bad-scope",
        "empty-group",
        "empty-partitions",
        "non-dict-partition",
        "duplicate-partition",
        "partition-missing-field",
        "partition-extra-field",
        "negative-offset",
        "bool-offset",
        "string-partition",
        "empty-topic",
        "beginning-after-committed",
        "committed-after-end",
    ],
)
def test_checkpoint_rejects_malformed_payload_shapes(tmp_path: Path, mutation: str) -> None:
    """载荷形状/Offset 边界非法一律 fail-closed（§3）。"""
    payload = _checkpoint_payload()
    entry = payload["partitions"][0]
    if mutation == "missing-key":
        payload.pop("scope")
    elif mutation == "extra-key":
        payload["extra"] = 1
    elif mutation == "bad-format":
        payload["format"] = 2
    elif mutation == "bad-scope":
        payload["scope"] = "farm"
    elif mutation == "empty-group":
        payload["group_id"] = ""
    elif mutation == "empty-partitions":
        payload["partitions"] = []
    elif mutation == "non-dict-partition":
        payload["partitions"] = ["not-a-dict"]
    elif mutation == "duplicate-partition":
        payload["partitions"] = [dict(entry), dict(entry)]
    elif mutation == "partition-missing-field":
        entry.pop("end_offset")
    elif mutation == "partition-extra-field":
        entry["bonus"] = 1
    elif mutation == "negative-offset":
        entry["committed_next_offset"] = -1
    elif mutation == "bool-offset":
        entry["end_offset"] = True
    elif mutation == "string-partition":
        entry["partition"] = "0"
    elif mutation == "empty-topic":
        entry["topic"] = ""
    elif mutation == "beginning-after-committed":
        entry["beginning_offset"] = 6
    elif mutation == "committed-after-end":
        entry["committed_next_offset"] = 13
    with pytest.raises(RecoveryPreflightError):
        _recovery_set(tmp_path, checkpoint=payload)


def test_checkpoint_must_match_the_approved_consumer_group(tmp_path: Path) -> None:
    """Checkpoint 的 Group 必须等于批准的 Storage Group（§3）。"""
    with pytest.raises(RecoveryPreflightError, match="approved Storage group"):
        _recovery_set(tmp_path, expected_group="other-group")
    with pytest.raises(RecoveryPreflightError, match="approved Storage group"):
        _recovery_set(tmp_path, expected_group="")


def test_checkpoint_file_must_be_a_regular_file(tmp_path: Path) -> None:
    """符号链接或非普通文件的 Checkpoint 证据不得使用（§3）。"""
    from storage_service.infrastructure.instance_recovery_preflight import _read_checkpoint

    real = _write_checkpoint(tmp_path)
    link = tmp_path / "link.json"
    link.symlink_to(real)
    with pytest.raises(RecoveryPreflightError, match="regular file"):
        _read_checkpoint(link)
    with pytest.raises(RecoveryPreflightError, match="regular file"):
        _read_checkpoint(tmp_path / "absent.json")


# ---------------------------------------------------------------------------
# 任务 §4 异常场景：错误 Group/Partition、Offset 越界、Blocked/未确认前缀
# ---------------------------------------------------------------------------


def test_identity_partition_missing_from_checkpoint_is_rejected(tmp_path: Path) -> None:
    """历史身份记录指向的 Partition 缺失 Checkpoint 证据必须拒绝（§3）。"""
    identities = [(_record("orphan"), b"p", _TOPIC, 9, 0), *_baseline_witnesses()]
    with pytest.raises(RecoveryPreflightError, match="not in Kafka checkpoint"):
        _recovery_set(tmp_path, identities=identities)


def test_blocked_partition_missing_from_checkpoint_is_rejected(tmp_path: Path) -> None:
    """Blocked Partition 缺失 Checkpoint 证据必须拒绝（§3）。"""
    blocked = (_TOPIC, 9, 3, "POISON", b"p")
    with pytest.raises(RecoveryPreflightError, match="blocked Kafka prefix"):
        _recovery_set(tmp_path, blocked=blocked)


def test_blocked_prefix_must_not_be_crossed(tmp_path: Path) -> None:
    """恢复证据越过 Blocked Offset 必须拒绝（§3/§4.5）。"""
    blocked = (_TOPIC, 0, 3, "TDENGINE_SCHEMA_CONFLICT", b"poison")
    checkpoint = _checkpoint_payload()
    checkpoint["partitions"][0]["committed_next_offset"] = 4
    with pytest.raises(RecoveryPreflightError, match="blocked Kafka prefix"):
        _recovery_set(tmp_path, blocked=blocked, checkpoint=checkpoint)


def test_identity_reservation_beyond_log_end_is_rejected(tmp_path: Path) -> None:
    """身份预约不得超出 Kafka End Offset（§3）。"""
    identities = [
        (_record("beyond"), b"p", _TOPIC, 0, 13),
        (_record("id-p1-3"), b"payload", _TOPIC, 1, 3),
        (_record("id-p2-1"), b"payload", _TOPIC, 2, 1),
    ]
    checkpoint = _checkpoint_payload()
    checkpoint["partitions"][0].update(committed_next_offset=13, end_offset=13)
    with pytest.raises(RecoveryPreflightError, match="exceeds Kafka log end"):
        _recovery_set(tmp_path, identities=identities, checkpoint=checkpoint)


def test_committed_position_beyond_reserved_identities_is_rejected(tmp_path: Path) -> None:
    """已提交位点越过账本预约证据（消费了未确认记录）必须拒绝（§4.5）。"""
    checkpoint = _checkpoint_payload()
    checkpoint["partitions"][0]["committed_next_offset"] = 7
    with pytest.raises(RecoveryPreflightError, match="reservation evidence"):
        _recovery_set(tmp_path, checkpoint=checkpoint)


def test_provenance_rows_are_not_manifest_entries_but_still_guarded(tmp_path: Path) -> None:
    """库/超表登记行是 DDL 溯源，不参与 manifest 闭包比对；未确认状态仍被拒绝。"""
    farms = {_FARM_A: (_DEVICE_A, "a")}
    database = WideSchema.database_name(_FARM_A)
    objects = {database: [_object_row(database, "a")]}
    source = tmp_path / "metadata-provenance.sqlite3"
    with MetadataStore(source) as store:
        _populate(store, farms=farms, objects=objects)
        connection = store._db()
        for name, label, table_name in (
            (database, "db-row", ""),
            (f"{database}.st_abcd_0123456789abcdef", "stable-row", ""),
        ):
            identity = _identity_json(label)
            connection.execute(
                "INSERT INTO storage_objects VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    name,
                    hashlib.sha256(identity.encode("utf-8")).hexdigest(),
                    identity,
                    "f" * 64,
                    "h" * 64,
                    database,
                    "stable-1",
                    table_name,
                    "c" * 64,
                    "2026-12-09T00:00:00Z",
                    "READY",
                ),
            )
    root = tmp_path / "root-prov"
    root.mkdir()
    ledger = root / "artifact"
    backup_instance_ledger(source, ledger)
    archive = _write_farm_archive(
        tmp_path / f"prov-archive-{uuid4().hex[:8]}",
        database=database,
        bindings=[(_FARM_A, _DEVICE_A, _device_config_id("a"), _point_table_id("a"))],
        pins={_point_table_id("a"): _point_table_id("a")[3:]},
        objects=[_object_triple(_object_row(database, "a"))],
    )
    result = verify_recovery_set(
        instance_ledger=ledger,
        farm_archives={_FARM_A: archive},
        kafka_checkpoint=_write_checkpoint(tmp_path),
        expected_group_id=_GROUP,
    )
    _assert_preflight_only(result)

    # CREATING 溯源行仍然全局拒绝：未确认物理 Schema 不得进入恢复集。
    source2 = tmp_path / "metadata-provenance-2.sqlite3"
    with MetadataStore(source2) as store:
        _populate(store, farms=farms, objects=objects)
        identity = _identity_json("db-row")
        store._db().execute(
            "INSERT INTO storage_objects VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                database,
                hashlib.sha256(identity.encode("utf-8")).hexdigest(),
                identity,
                "f" * 64,
                "h" * 64,
                database,
                "stable-1",
                "",
                "c" * 64,
                "2026-12-09T00:00:00Z",
                "CREATING",
            ),
        )
    ledger2 = root / "artifact-2"
    backup_instance_ledger(source2, ledger2)
    with pytest.raises(RecoveryPreflightError, match="unconfirmed"):
        verify_recovery_set(
            instance_ledger=ledger2,
            farm_archives={_FARM_A: archive},
            kafka_checkpoint=_write_checkpoint(tmp_path),
            expected_group_id=_GROUP,
        )


def test_unconfirmed_physical_schema_reservation_is_rejected(tmp_path: Path) -> None:
    """CREATING（未确认）物理 Schema 预约不得进入恢复集（§3）。"""
    with pytest.raises(RecoveryPreflightError, match="unconfirmed"):
        _recovery_set(tmp_path, unconfirmed=True)


# ---------------------------------------------------------------------------
# 任务 §4：Farm 缺失/重复/跨 Farm 混用、Pin/Schema/绑定一致、工件篡改
# ---------------------------------------------------------------------------


def test_missing_or_extra_farm_archives_are_rejected(tmp_path: Path) -> None:
    """Farm 备份范围必须与实例账本完全一致（§3）。"""
    with pytest.raises(RecoveryPreflightError, match="all instance farms"):
        verify_recovery_set(
            instance_ledger=_ledger_artifact(tmp_path),
            farm_archives={},
            kafka_checkpoint=_write_checkpoint(tmp_path),
            expected_group_id=_GROUP,
        )
    farms = {_FARM_A: (_DEVICE_A, "a"), _FARM_B: (_DEVICE_B, "b")}
    ledger = _ledger_artifact(tmp_path, farms=farms)
    database = WideSchema.database_name(_FARM_A)
    archive = _write_farm_archive(
        tmp_path / f"only-a-{uuid4().hex[:8]}",
        database=database,
        bindings=[(_FARM_A, _DEVICE_A, _device_config_id("a"), _point_table_id("a"))],
        pins={_point_table_id("a"): _point_table_id("a")[3:]},
        objects=[_object_triple(_object_row(database, "a"))],
    )
    with pytest.raises(RecoveryPreflightError, match="incomplete or extra Farm archive scopes"):
        verify_recovery_set(
            instance_ledger=ledger,
            farm_archives={_FARM_A: archive},
            kafka_checkpoint=_write_checkpoint(tmp_path),
            expected_group_id=_GROUP,
        )


def test_cross_farm_archive_mixing_is_rejected(tmp_path: Path) -> None:
    """把 Farm B 的工件冒充 Farm A 提交必须因数据库身份不符被拒绝（§3）。"""
    farms = {_FARM_A: (_DEVICE_A, "a"), _FARM_B: (_DEVICE_B, "b")}
    ledger = _ledger_artifact(tmp_path, farms=farms)
    archives: dict[str, Path] = {}
    for farm, (device, label) in farms.items():
        database = WideSchema.database_name(farm)
        archives[farm] = _write_farm_archive(
            tmp_path / f"swap-{farm}-{uuid4().hex[:8]}",
            database=database,
            bindings=[(farm, device, _device_config_id(label), _point_table_id(label))],
            pins={_point_table_id(label): _point_table_id(label)[3:]},
            objects=[_object_triple(_object_row(database, label))],
        )
    with pytest.raises(RuntimeError, match="identity mismatch"):
        verify_recovery_set(
            instance_ledger=ledger,
            farm_archives={_FARM_A: archives[_FARM_B], _FARM_B: archives[_FARM_A]},
            kafka_checkpoint=_write_checkpoint(tmp_path),
            expected_group_id=_GROUP,
        )


def test_semantic_pin_drift_is_rejected(tmp_path: Path) -> None:
    """账本语义 Pin 与 Farm 工件不一致必须拒绝（§3：语义 Pin 一致）。"""
    with pytest.raises(RecoveryPreflightError, match="semantic pins"):
        _recovery_set(tmp_path, archive_tamper="pins")


def test_historical_binding_closure_mismatch_is_rejected(tmp_path: Path) -> None:
    """账本历史设备绑定与工件闭包不一致必须拒绝（§3：绑定一致）。"""
    farms = {_FARM_A: (_DEVICE_A, "a")}
    ledger = _ledger_artifact(tmp_path, farms=farms)
    database = WideSchema.database_name(_FARM_A)
    archive = _write_farm_archive(
        tmp_path / f"wrong-bindings-{uuid4().hex[:8]}",
        database=database,
        bindings=[(_FARM_A, "wtg-other", _device_config_id("a"), _point_table_id("a"))],
        pins={_point_table_id("a"): _point_table_id("a")[3:]},
        objects=[_object_triple(_object_row(database, "a"))],
    )
    with pytest.raises(RecoveryPreflightError, match="binding closure"):
        verify_recovery_set(
            instance_ledger=ledger,
            farm_archives={_FARM_A: archive},
            kafka_checkpoint=_write_checkpoint(tmp_path),
            expected_group_id=_GROUP,
        )


def test_physical_schema_closure_mismatch_is_rejected(tmp_path: Path) -> None:
    """工件 wide_schema_ownership 与账本 storage_objects 不一致必须拒绝。"""
    farms = {_FARM_A: (_DEVICE_A, "a")}
    database = WideSchema.database_name(_FARM_A)
    objects = {database: [_object_row(database, "a")]}
    ledger = _ledger_artifact(tmp_path, farms=farms, objects=objects)
    archive = _write_farm_archive(
        tmp_path / f"wrong-objects-{uuid4().hex[:8]}",
        database=database,
        bindings=[(_FARM_A, _DEVICE_A, _device_config_id("a"), _point_table_id("a"))],
        pins={_point_table_id("a"): _point_table_id("a")[3:]},
        objects=[_object_triple(_object_row(database, "other"))],
    )
    with pytest.raises(RecoveryPreflightError, match="physical schema closure"):
        verify_recovery_set(
            instance_ledger=ledger,
            farm_archives={_FARM_A: archive},
            kafka_checkpoint=_write_checkpoint(tmp_path),
            expected_group_id=_GROUP,
        )


@pytest.mark.parametrize(
    "tamper",
    ["payload-tamper", "payload-missing", "stray-file", "manifest-missing", "manifest-truncated"],
)
def test_tampered_or_partial_farm_artifacts_fail_closed(tmp_path: Path, tamper: str) -> None:
    """工件篡改、缺失、部分损坏（进程中断痕迹）不得通过预检（§4.8/§4.10）。"""
    with pytest.raises(RuntimeError):
        _recovery_set(tmp_path, archive_tamper=tamper)


@pytest.mark.parametrize("tamper", ["hash", "permissions", "extra-file"])
def test_tampered_instance_ledger_artifacts_fail_closed(tmp_path: Path, tamper: str) -> None:
    """实例账本篡改、越权权限、多余文件不得通过预检（§4.8）。"""
    with pytest.raises(RuntimeError):
        _recovery_set(tmp_path, ledger_tamper=tamper)


def test_symlink_farm_scope_is_untrusted(tmp_path: Path) -> None:
    """Farm 工件目录为符号链接时不得信任（§3：路径校验）。"""
    farms = {_FARM_A: (_DEVICE_A, "a")}
    ledger = _ledger_artifact(tmp_path, farms=farms)
    database = WideSchema.database_name(_FARM_A)
    real = _write_farm_archive(
        tmp_path / f"real-archive-{uuid4().hex[:8]}",
        database=database,
        bindings=[(_FARM_A, _DEVICE_A, _device_config_id("a"), _point_table_id("a"))],
        pins={_point_table_id("a"): _point_table_id("a")[3:]},
        objects=[_object_triple(_object_row(database, "a"))],
    )
    link = tmp_path / "link-archive"
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(RecoveryPreflightError, match="untrusted Farm archive"):
        verify_recovery_set(
            instance_ledger=ledger,
            farm_archives={_FARM_A: link},
            kafka_checkpoint=_write_checkpoint(tmp_path),
            expected_group_id=_GROUP,
        )


# ---------------------------------------------------------------------------
# checkpoint 写入器与 CLI
# ---------------------------------------------------------------------------


def test_write_checkpoint_creates_restricted_exclusive_file(tmp_path: Path) -> None:
    """写入器必须 0o600、排他创建、拒绝覆盖与符号链接（§3：无越界写入副作用）。"""
    payload = _checkpoint_payload()
    destination = tmp_path / "out" / "checkpoint.json"
    destination.parent.mkdir()
    write_kafka_checkpoint(destination, payload)
    assert oct(destination.stat().st_mode & 0o777) == "0o600"
    assert json.loads(destination.read_text()) == payload
    with pytest.raises(FileExistsError):
        write_kafka_checkpoint(destination, payload)
    link = tmp_path / "out" / "link.json"
    link.symlink_to(destination)
    with pytest.raises(OSError):
        write_kafka_checkpoint(link, payload)
    with pytest.raises(RecoveryPreflightError, match="byte budget"):
        write_kafka_checkpoint(
            tmp_path / "out" / "big.json",
            {
                **payload,
                "partitions": [
                    {
                        "topic": _TOPIC,
                        "partition": index,
                        "beginning_offset": 0,
                        "committed_next_offset": 0,
                        "end_offset": 0,
                    }
                    for index in range(12000)
                ],
            },
        )


def test_write_checkpoint_failure_leaves_no_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """写入中断不得留下可被误认为完整证据的残留文件（§4.10）。"""
    destination = tmp_path / "checkpoint.json"
    calls = {"n": 0}

    def flaky_fsync(fd: int) -> None:
        calls["n"] += 1
        raise OSError("injected fsync failure")

    monkeypatch.setattr(os, "fsync", flaky_fsync)
    with pytest.raises(OSError, match="injected fsync failure"):
        write_kafka_checkpoint(destination, _checkpoint_payload())
    assert not destination.exists()
    assert calls["n"] >= 1


def test_cli_rejects_duplicate_farm_arguments(tmp_path: Path) -> None:
    """CLI 重复 --farm 必须拒绝（§3：CLI 参数处理）。"""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "storage_service.infrastructure.instance_recovery_preflight",
            "preflight",
            "--ledger",
            str(tmp_path),
            "--kafka-checkpoint",
            str(tmp_path / "c.json"),
            "--expected-group-id",
            _GROUP,
            "--farm",
            "farm-a=/x",
            "--farm",
            "farm-a=/y",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "FARM_ID=BACKUP_DIRECTORY" in result.stderr


def test_cli_preflight_prints_only_preflight_only_json(tmp_path: Path) -> None:
    """CLI 成功输出必须携带 PREFLIGHT_ONLY 与 restoration_authorized=false。"""
    farms = {_FARM_A: (_DEVICE_A, "a")}
    database = WideSchema.database_name(_FARM_A)
    objects = {database: [_object_row(database, "a")]}
    ledger = _ledger_artifact(tmp_path, farms=farms, objects=objects)
    archive = _write_farm_archive(
        tmp_path / f"cli-archive-{uuid4().hex[:8]}",
        database=database,
        bindings=[(_FARM_A, _DEVICE_A, _device_config_id("a"), _point_table_id("a"))],
        pins={_point_table_id("a"): _point_table_id("a")[3:]},
        objects=[_object_triple(_object_row(database, "a"))],
    )
    checkpoint = _write_checkpoint(tmp_path)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "storage_service.infrastructure.instance_recovery_preflight",
            "preflight",
            "--ledger",
            str(ledger),
            "--kafka-checkpoint",
            str(checkpoint),
            "--expected-group-id",
            _GROUP,
            "--farm",
            f"{_FARM_A}={archive}",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    _assert_preflight_only(payload)


# ---------------------------------------------------------------------------
# 模块安全属性（§3：无隐式恢复/Commit/Seek/写入副作用）
# ---------------------------------------------------------------------------


def test_module_source_contains_no_restore_or_offset_write_paths() -> None:
    """静态守卫：预检模块不得出现恢复执行、Seek、Commit 或 DDL 写路径。"""
    from storage_service.infrastructure import instance_recovery_preflight as module

    source = Path(module.__file__).read_text(encoding="utf-8")
    for forbidden in (
        ".seek(",
        ".commit(",
        "consumer.subscribe",
        "producer.send",
        "executescript",
        "INSERT INTO",
        "DELETE FROM",
        "DROP TABLE",
        "taosdump",
    ):
        assert forbidden not in source, f"预检模块不得包含写入/恢复路径: {forbidden}"
    assert "PREFLIGHT_ONLY" in source
    assert "restoration_authorized" in source


def test_checkpoint_evidence_rejects_non_integer_partition_identity() -> None:
    """KafkaPartitionEvidence 解析层独立拒绝非整型身份（bool 亦非法）。"""
    raw = {
        "topic": "t",
        "partition": 1,
        "beginning_offset": 0,
        "committed_next_offset": 1,
        "end_offset": 2,
    }
    evidence = KafkaPartitionEvidence.parse(raw)
    assert evidence.partition == 1
    bad = dict(raw)
    bad["partition"] = 1.0
    with pytest.raises(RecoveryPreflightError):
        KafkaPartitionEvidence.parse(bad)
    bad["partition"] = True
    with pytest.raises(RecoveryPreflightError):
        KafkaPartitionEvidence.parse(bad)
