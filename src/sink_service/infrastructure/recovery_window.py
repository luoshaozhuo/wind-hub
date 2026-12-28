"""仅在可靠角色停机和经授权的重投时核对未决窗口。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import stat
import uuid
from contextlib import suppress
from pathlib import Path
from typing import Any

from sink_service.infrastructure.ownership import OwnershipJournal


def _publish(path: Path, data: dict[str, Any], *, exclusive: bool = False) -> None:
    """同目录原子发布，未完成的临时文件不能成为接管凭据。"""
    temp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    try:
        fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf8") as stream:
            json.dump(data, stream, sort_keys=True, separators=(",", ":"))
            stream.flush()
            # 只变更新建的私有临时文件。旧围栏、证据和挂载目录一律不改权限。
            owner = path.parent.stat()
            if os.geteuid() != owner.st_uid:
                os.fchown(stream.fileno(), owner.st_uid, owner.st_gid)
            os.fchmod(stream.fileno(), 0o600)
            os.fsync(stream.fileno())
        if exclusive:
            with suppress(FileExistsError):
                os.link(temp, path)
        else:
            os.replace(temp, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temp.unlink(missing_ok=True)


def save_window(marker: Path, records: list[dict[str, Any]]) -> Path:
    owner = OwnershipJournal.read_fence(marker)
    token = owner["token"]
    if owner["phase"] != "active" or owner["role"] != "reliable" or token != uuid.UUID(token).hex:
        raise RuntimeError("reliable window requires an active owner")
    path = marker.parent / f"{token}.pending.json"
    _publish(
        path,
        {
            "owner_sha256": hashlib.sha256(token.encode()).hexdigest(),
            "service_id": owner["service_id"],
            "config_hash": owner["config_hash"],
            "record_count": len(records),
            "records": records,
        },
    )
    return path


def _ledger(directory: Path, service: str) -> Path:
    return directory / (hashlib.sha256(service.encode()).hexdigest() + ".settled.json")


def load_matches(directory: Path, service: str) -> dict[str, dict[str, Any]]:
    try:
        data = OwnershipJournal.read_fence(_ledger(directory, service))
    except FileNotFoundError:
        return {}
    stat = _ledger(directory, service).stat()
    if stat.st_uid != directory.stat().st_uid or stat.st_mode & 0o777 != 0o600:
        raise PermissionError("invalid reliable settlement owner or mode")
    if data.get("service_id") != service or not isinstance(data.get("matches"), dict):
        raise RuntimeError("invalid reliable settlement ledger")
    matches = data["matches"]
    if data.get("sha256") != _checksum(matches):
        raise RuntimeError("invalid reliable settlement checksum")
    _validate_positions(matches)
    return dict(matches)


def _checksum(matches: dict[str, dict[str, Any]]) -> str:
    return hashlib.sha256(
        json.dumps(matches, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _validate_source(row: dict[str, Any]) -> None:
    if not isinstance(row, dict) or any(
        not isinstance(row.get(field), str) or not row[field].strip()
        for field in (
            "delivery",
            "durable",
            "stream",
            "config_hash",
            "sink",
            "topic",
            "cluster_id",
            "topic_id",
            "batch_id",
            "record_id",
            "sha256",
        )
    ):
        raise ValueError("invalid reliable record")
    # 源流和 Durable 均须有创建代次，旧窗口缺失的身份不可推断。
    epoch = row.get("source_epoch")
    parts = epoch.split("/") if isinstance(epoch, str) else []
    if len(parts) != 2 or any(part.strip() in {"", "None"} for part in parts):
        raise ValueError("invalid reliable source epoch")
    if len(row["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in row["sha256"]):
        raise ValueError("invalid reliable record digest")


def _validate_positions(matches: dict[str, dict[str, Any]]) -> None:
    positions = set()
    sources: dict[tuple[str, str], str] = {}
    targets: dict[tuple[str, str], tuple[str, str]] = {}
    for key, row in matches.items():
        _validate_source(row)
        source = (row["stream"], row["durable"])
        if sources.setdefault(source, row["source_epoch"]) != row["source_epoch"]:
            raise ValueError("mixed JetStream source generations")
        epoch = (row["cluster_id"], row["topic_id"])
        if targets.setdefault((row["sink"], row["topic"]), epoch) != epoch:
            raise ValueError("mixed Kafka target generations")
        if (
            type(row.get("sequence")) is not int
            or not 0 < row["sequence"] < 2**64
            or key != f"{row['durable']}/{row['stream']}/{row['sequence']}"
        ):
            raise ValueError("invalid reliable source position")
        if row.get("state") == "NOT_WRITTEN" and "partition" not in row and "offset" not in row:
            continue
        if row.get("state") != "MATCHED":
            raise ValueError("invalid reliable settlement state")
        if any(
            type(row.get(k)) is not int or not 0 <= row[k] < 2**bits
            for k, bits in (("partition", 31), ("offset", 63))
        ):
            raise ValueError("invalid reliable position")
        pos = (*epoch, row["partition"], row["offset"])
        if pos in positions:
            raise ValueError("conflicting reliable position")
        positions.add(pos)


def approve_window(
    directory: Path, service: str, token: str, config_hash: str, evidence: Path | None, ticket: str
) -> str:
    """核对外部逐项结论。未写入必须有独立证明，不能由查询为空推断。"""
    path = directory / f"{token}.pending.json"
    window = OwnershipJournal.read_fence(path)
    if path.stat().st_uid != directory.stat().st_uid:
        raise PermissionError("Sink snapshot UID mismatch")
    if (
        window.get("service_id") != service
        or window.get("config_hash") != config_hash
        or window.get("owner_sha256") != hashlib.sha256(token.encode()).hexdigest()
    ):
        raise ValueError("recovery owner mismatch")
    records = window.get("records")
    if (
        not isinstance(records, list)
        or type(window.get("record_count")) is not int
        or window["record_count"] != len(records)
    ):
        raise ValueError("invalid reliable window")
    for row in records:
        _validate_source(row)
        if type(row.get("sequence")) is not int or not 0 < row["sequence"] < 2**64:
            raise ValueError("invalid reliable source position")
    if not ticket.strip():
        raise ValueError("empty reliable settlement ticket")
    if evidence is None:
        raise ValueError("independent reliable settlement evidence required")
    proof = OwnershipJournal.read_fence(evidence)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    decisions = proof.get("decisions")
    if (
        proof.get("window_sha256") != digest
        or proof.get("ticket") != ticket
        or not isinstance(decisions, list)
        or len(decisions) != len(records)
    ):
        raise ValueError("incomplete or stale reliable settlement evidence")
    matches = load_matches(directory, service)
    partial = directory / f"{token}.partial.json"
    final = directory / f"{token}.decisions.json"
    for previous in (partial, final):
        try:
            prior = OwnershipJournal.read_fence(previous)
        except FileNotFoundError:
            continue
        stat = previous.stat()
        if stat.st_uid != directory.stat().st_uid or stat.st_mode & 0o777 != 0o600:
            raise PermissionError("invalid reliable proof owner")
        old = prior.get("decisions")
        if (
            prior.get("ticket") != ticket
            or prior.get("window_sha256") != digest
            or not isinstance(old, list)
            or len(old) != len(records)
            or any(
                not isinstance(item, dict)
                or item.get("record") != row
                or (item.get("state") != "UNKNOWN" and item != new)
                for row, item, new in zip(records, old, decisions, strict=True)
            )
        ):
            raise ValueError("conflicting reliable settlement proof")
    unresolved = 0
    seen: set[str] = set()
    for row, decision in zip(records, decisions, strict=True):
        key = f"{row['durable']}/{row['stream']}/{row['sequence']}"
        if (
            key in seen
            or row["config_hash"] != config_hash
            or not isinstance(decision, dict)
            or not isinstance(decision.get("record"), dict)
            or type(decision["record"].get("sequence")) is not int
            or decision.get("record") != row
            or not isinstance(decision.get("reference"), str)
            or not decision["reference"].strip()
        ):
            raise ValueError("unresolved reliable record identity")
        seen.add(key)
        state = decision.get("state")
        if state != "MATCHED" and ("partition" in decision or "offset" in decision):
            raise ValueError("unexpected reliable target position")
        if state != "NOT_WRITTEN" and decision.get("confirmed_not_written") is True:
            raise ValueError("contradictory reliable settlement")
        if state == "UNKNOWN":
            unresolved += 1
            continue
        prior_row = matches.get(key)
        if prior_row and prior_row.get("state") == "NOT_WRITTEN":
            if prior_row != {**row, "state": "NOT_WRITTEN"}:
                raise ValueError("conflicting retry identity")
            # 授权重投后再次中断，新窗口可以证明同一源已写。
            del matches[key]
        if state == "NOT_WRITTEN" and key not in matches:
            if decision.get("confirmed_not_written") is not True:
                raise ValueError("non-write must be independently proven")
            matches[key] = {**row, "state": "NOT_WRITTEN"}
            continue
        if state != "MATCHED" or any(
            type(decision.get(k)) is not int or decision[k] < 0 for k in ("partition", "offset")
        ):
            raise ValueError("unknown reliable target outcome")
        value = {
            **row,
            "state": "MATCHED",
            "partition": decision["partition"],
            "offset": decision["offset"],
        }
        if matches.setdefault(key, value) != value:
            raise ValueError("conflicting reliable settlement")
    _validate_positions(matches)
    if unresolved:
        # 分次登记不写运行台账、不归档 owner，也不允许提前重投。
        if unresolved < len(records):
            _publish(partial, proof)
        raise ValueError(f"unknown reliable target outcome: {unresolved} pending")
    _publish(final, proof)
    _publish(
        _ledger(directory, service),
        {"service_id": service, "matches": matches, "sha256": _checksum(matches)},
    )
    ledger = _ledger(directory, service).stat()
    if ledger.st_uid != directory.stat().st_uid or ledger.st_mode & 0o777 != 0o600:
        raise PermissionError("Sink settlement is not private to service UID")
    if load_matches(directory, service) != matches:
        raise RuntimeError("reliable settlement verification failed")
    return hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).hexdigest()


async def confirm_offset(
    servers: list[str],
    match: dict[str, Any],
    payload: bytes | None = None,
    *,
    expected_sha256: str | None = None,
) -> None:
    """用无消费组只读客户端复核实际记录，不提交任何位点。"""
    from aiokafka import AIOKafkaConsumer, TopicPartition

    from sink_service.infrastructure.adapters.outbound.kafka_identity import topic_identity

    async def check() -> None:
        if await topic_identity(client._client, match["topic"]) != (
            match["cluster_id"],
            match["topic_id"],
        ):
            raise RuntimeError("Kafka generation mismatch")

    if (payload is None) == (expected_sha256 is None):
        raise ValueError("exactly one expected payload or digest required")
    tp = TopicPartition(match["topic"], match["partition"])
    client = AIOKafkaConsumer(
        bootstrap_servers=servers,
        group_id=None,
        enable_auto_commit=False,
        auto_offset_reset="none",
        isolation_level="read_committed",
    )
    try:
        async with asyncio.timeout(5):
            await client.start()
            await check()
            client.assign([tp])
            client.seek(tp, match["offset"])
            value = await client.getone(tp)
            await check()
            if (
                (value.topic, value.partition, value.offset)
                != (
                    tp.topic,
                    tp.partition,
                    match["offset"],
                )
                or not isinstance(value.value, bytes)
                or (
                    value.value != payload
                    if payload is not None
                    else hashlib.sha256(value.value).hexdigest() != expected_sha256
                )
            ):
                raise RuntimeError("reliable settlement Kafka readback mismatch")
    finally:
        await client.stop()


def retire_confirmed(directory: Path, service: str, confirmed: set[str]) -> None:
    """仅持有活动围栏的单一工作进程可按同代 Durable 的连续确认位点缩减台账。"""
    matches = load_matches(directory, service)
    remaining = {key: row for key, row in matches.items() if key not in confirmed}
    if len(remaining) < len(matches):
        _publish(
            _ledger(directory, service),
            {"service_id": service, "matches": remaining, "sha256": _checksum(remaining)},
        )
        if load_matches(directory, service) != remaining:
            raise RuntimeError("reliable retirement verification failed")


def _target_file(directory: Path, service: str, sink: str) -> Path:
    key = hashlib.sha256(json.dumps([service, sink]).encode()).hexdigest()
    return directory / (key + ".target.json")


def saved_target_binding(directory: Path, service: str, sink: str, topic: str) -> tuple[str, str]:
    """只读既有绑定供离线退出使用，不据此准许发送。"""
    path = _target_file(directory, service, sink)
    meta = path.lstat()
    if (
        not stat.S_ISREG(meta.st_mode)
        or meta.st_uid != directory.stat().st_uid
        or meta.st_mode & 0o077
    ):
        raise RuntimeError("persisted Kafka generation mismatch")
    row = OwnershipJournal.read_fence(path)
    cluster, target = row.get("cluster_id"), row.get("topic_id")
    if (
        not isinstance(cluster, str)
        or not cluster.strip()
        or not isinstance(target, str)
        or not target.strip()
        or row
        != {
            "service": service,
            "sink": sink,
            "topic": topic,
            "cluster_id": cluster,
            "topic_id": target,
        }
    ):
        raise RuntimeError("persisted Kafka generation mismatch")
    return cluster, target


def verify_target_binding(
    directory: Path, service: str, sink: str, topic: str, epoch: tuple[str, str]
) -> None:
    """首次可信部署只创建一次，任何后继进程均须核对原目标。"""
    expected = {
        "service": service,
        "sink": sink,
        "topic": topic,
        "cluster_id": epoch[0],
        "topic_id": epoch[1],
    }
    if not all(isinstance(v, str) and v.strip() for v in expected.values()):
        raise ValueError("incomplete Kafka identity")
    path = _target_file(directory, service, sink)
    if not path.exists():
        _publish(path, expected, exclusive=True)
    if saved_target_binding(directory, service, sink, topic) != epoch:
        raise RuntimeError("persisted Kafka generation mismatch")


class DeliveryReceipts:
    """只保存同一源窗口的投递状态，不保存正文或凭据。"""

    def __init__(
        self, directory: Path, service: str, delivery: str, binding: str, limit: int
    ) -> None:
        key = hashlib.sha256(json.dumps([service, delivery]).encode()).hexdigest()
        self.path = directory / (key + ".receipts.json")
        self.binding = binding
        self.limit = limit

    def save(self, rows: dict[int, tuple[str, str]]) -> None:
        data = {str(seq): list(value) for seq, value in rows.items()}
        _publish(
            self.path,
            {"binding": self.binding, "entries": data, "sha256": self._digest(self.binding, data)},
        )

    @staticmethod
    def _digest(binding: str, entries: dict[str, list[str]]) -> str:
        return hashlib.sha256(
            json.dumps([binding, entries], sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def load(self) -> dict[int, tuple[str, str]]:
        try:
            info = self.path.lstat()
        except FileNotFoundError:
            return {}
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_mode & 0o777 != 0o600
            or info.st_size > 4096 + self.limit * 160
            or info.st_uid != self.path.parent.stat().st_uid
        ):
            raise ValueError("unsafe reliable receipt file")
        data = OwnershipJournal.read_fence(self.path)
        entries = data.get("entries")
        binding = data.get("binding")
        if (
            not isinstance(entries, dict)
            or not isinstance(binding, str)
            or len(entries) > self.limit
            or self._digest(binding, entries) != data.get("sha256")
            or (entries and binding != self.binding)
        ):
            raise ValueError("invalid reliable receipt binding or checksum")
        rows = {}
        for key, value in entries.items():
            if not (
                key.isdecimal()
                and str(int(key)) == key
                and 0 < int(key) < 2**64
                and isinstance(value, list)
                and len(value) == 2
                and value[0] in ("pending", "confirmed")
                and isinstance(value[1], str)
                and len(value[1]) == 64
                and all(ch in "0123456789abcdef" for ch in value[1])
            ):
                raise ValueError("invalid reliable receipt entry")
            rows[int(key)] = (value[0], value[1])
        return rows
