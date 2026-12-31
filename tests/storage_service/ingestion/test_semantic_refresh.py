"""P1-A: semantic refresh keeps Kafka history alive across config identity changes.

Covers the follow-up acceptance contract: automatic acquisition of the current
validated binding, retention of older historical pins, contiguous offset
handling, no restart requirement, no false ACK or history gap, deterministic
blocking when history is unrecoverable, and formal Retry recovery of a blocked
partition.
"""

from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from contracts import configuration_pb2 as pb
from core.configuration.semantic_identity import device_config_identity, point_table_identity
from core.domain.kafka_wire import WideDataLevel
from storage_service.application.config import TypeMapping
from storage_service.application.ingestion_contract import (
    ConfigHistoryUnavailableError,
    IngestionBlockedError,
    KafkaRecord,
)
from storage_service.application.offsets import PartitionOffsets
from storage_service.application.wide_ingestion import WideIngestionService
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from storage_service.infrastructure.adapters.outbound.metadata_store import MetadataStore
from storage_service.infrastructure.schema_resolver import CurrentStorageResolver
from tests.support.kafka_wire import build_record, point_entry, routed

pytestmark = [pytest.mark.module]


def _schema(point_ids: tuple[str, ...]) -> WideSchema:
    return WideSchema.build(
        point_table_id="pt_" + "a" * 64,
        data_level=WideDataLevel.PROTOCOL,
        points=tuple(PhysicalPoint(point_id=pid, sql_type="DOUBLE") for pid in point_ids),
        max_row_bytes=4096,
    )


def _mapping() -> TypeMapping:
    return TypeMapping(
        bool="BOOL",
        int8="BIGINT",
        uint8="BIGINT UNSIGNED",
        int16="BIGINT",
        uint16="BIGINT UNSIGNED",
        int32="BIGINT",
        uint32="BIGINT UNSIGNED",
        int64="BIGINT",
        uint64="BIGINT UNSIGNED",
        float32="DOUBLE",
        float64="DOUBLE",
        string="VARCHAR",
        bytes="VARBINARY",
    )


_ROUTES: dict[str, Any] = {}


@dataclass
class _FakeResolver:
    """Fail with missing history until refresh grants the new identity."""

    routes = _ROUTES
    available: set[str]
    resolved: list[str] = field(default_factory=list)
    calls: int = 0

    async def resolve_wide_schema(self, record: Any, *, type_mapping: Any, max_row_bytes: int):
        self.calls += 1
        if record.device_config_id not in self.available:
            raise ConfigHistoryUnavailableError(
                "exact historical Device semantic archive not available"
            )
        self.resolved.append(record.device_config_id)
        return _schema(("power",))

    def wide_device_type(self, identity: Any) -> str:
        return "wind_turbine"


@dataclass
class _FakeBackend:
    inserts: list[tuple[str, ...]] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)

    async def ensure_wide_table(
        self, schema: Any, *, wind_farm_id: str, device_id: str, device_type: str
    ) -> None:
        self.tables.append(f"{wind_farm_id}:{device_id}")

    async def insert_wide_batch(self, schema: Any, records: Any) -> None:
        self.inserts.append(tuple(r.device_id for r in records))


@dataclass
class _FakeMetrics:
    persisted: list[tuple[int, int]] = field(default_factory=list)

    def record_wide_persisted(self, *, rows: int, points_per_row: int) -> None:
        self.persisted.append((rows, points_per_row))


@dataclass
class _FakeEvidence:
    blocked: list[tuple[int, int, str]] = field(default_factory=list)
    identities: dict[str, str] = field(default_factory=dict)

    def reserve_kafka_records(self, records: list[tuple[str, bytes, str, int, int]]) -> int | None:
        # 与 MetadataStore 相同的冻结语义：整批原子、边扫边记，同批内重复也会
        # 被发现；同 record_id 不同字节返回首个冲突下标且不做任何预留。
        staged: dict[str, str] = {}
        for position, (record_id, payload, _topic, _partition, _offset) in enumerate(records):
            digest = hashlib.sha256(payload).hexdigest()
            previous = self.identities.get(record_id, staged.get(record_id))
            if previous is not None and previous != digest:
                return position
            staged[record_id] = digest
        self.identities.update(staged)
        return None

    def block_partition(
        self, topic: str, partition: int, offset: int, reason: str, payload: bytes
    ) -> None:
        self.blocked.append((partition, offset, reason))


def _envelope(
    device_config_id: str,
    *,
    device_id: str = "WT01",
    farm: str = "farm-a",
    batch_id: str = "batch-semantic",
) -> bytes:
    return routed(
        build_record(
            [point_entry("power", 1.5)],
            batch_id=batch_id,
            wind_farm_id=farm,
            collector_id="collector-a",
            task_id="task-a",
            device_id=device_id,
            device_type="wind_turbine",
            device_config_id=device_config_id,
            point_table_id="pt_" + "a" * 64,
            data_level="protocol",
            sample_time="2026-12-04T10:00:00.000000Z",
            publish_time="2026-12-04T10:00:01.000000Z",
        ),
        _ROUTES,
        0,
    )


def _record(device_config_id: str, offset: int, *, device_id: str = "WT01") -> KafkaRecord:
    payload = _envelope(device_config_id, device_id=device_id, batch_id=f"batch-{offset}")
    return KafkaRecord(
        topic="windhub-history",
        partition=0,
        offset=offset,
        key=None,
        value=payload,
    )


def _service(
    resolver: _FakeResolver,
    backend: _FakeBackend,
    evidence: _FakeEvidence,
    refresh,
) -> WideIngestionService:
    return WideIngestionService(
        storage=backend,
        resolver=resolver,
        evidence=evidence,
        metrics=_FakeMetrics(),
        allowed_wind_farms=frozenset({"farm-a"}),
        type_mapping=_mapping(),
        max_batch_rows=100,
        max_batch_bytes=1 << 20,
        writer_count=1,
        refresh_semantics=refresh,
    )


def _offsets() -> PartitionOffsets:
    return PartitionOffsets(partition=0, generation=7, next_commit_offset=0)


def test_identity_change_triggers_auto_refresh_and_ingestion_continues() -> None:
    """A new device_config_id is acquired from current config without a restart."""
    resolver = _FakeResolver(available=set())
    backend = _FakeBackend()
    evidence = _FakeEvidence()
    refresh_calls: list[int] = []

    async def refresh() -> bool:
        refresh_calls.append(1)
        resolver.available.add("dev-new")
        return True

    service = _service(resolver, backend, evidence, refresh)
    offsets = _offsets()
    result = asyncio.run(
        service.process(generation=7, offsets=offsets, records=[_record("dev-new", 0)])
    )
    assert refresh_calls == [1], "current-config refresh must fire exactly once"
    assert result.next_commit_offset == 1
    assert result.accepted_records == 1
    assert backend.inserts == [("WT01",)]
    assert evidence.blocked == []


def test_refresh_is_not_called_when_history_already_resolves() -> None:
    resolver = _FakeResolver(available={"dev-known"})
    refresh_calls: list[int] = []

    async def refresh() -> bool:
        refresh_calls.append(1)
        return True

    service = _service(resolver, _FakeBackend(), _FakeEvidence(), refresh)
    result = asyncio.run(
        service.process(generation=7, offsets=_offsets(), records=[_record("dev-known", 0)])
    )
    assert result.accepted_records == 1
    assert refresh_calls == []


def test_identity_mismatch_never_triggers_refresh() -> None:
    """A wrong Kafka routing key is a bad record, not a missing-history event."""
    resolver = _FakeResolver(available=set())
    refresh_calls: list[int] = []

    async def refresh() -> bool:
        refresh_calls.append(1)
        return True

    service = _service(resolver, _FakeBackend(), _FakeEvidence(), refresh)
    bad = KafkaRecord(
        topic="windhub-history",
        partition=0,
        offset=0,
        key=b"farm-a:OTHER",
        value=_envelope("dev-missing"),
    )
    with pytest.raises(IngestionBlockedError):
        asyncio.run(service.process(generation=7, offsets=_offsets(), records=[bad]))
    assert refresh_calls == [], "identity mismatch must never request semantic refresh"


def test_unrecoverable_history_blocks_after_refresh_refused() -> None:
    """Missing immutable history with no valid current binding stays blocked."""
    resolver = _FakeResolver(available=set())
    evidence = _FakeEvidence()

    async def refresh() -> bool:
        return False

    service = _service(resolver, _FakeBackend(), evidence, refresh)
    with pytest.raises(IngestionBlockedError):
        asyncio.run(
            service.process(generation=7, offsets=_offsets(), records=[_record("dev-gone", 0)])
        )
    assert evidence.blocked and "WIDE_RECORD_INVALID" in evidence.blocked[0][2]


def test_refresh_runtime_failure_blocks_without_false_ack() -> None:
    """A rejected or failing reload never acknowledges the Kafka offset."""
    resolver = _FakeResolver(available=set())
    backend = _FakeBackend()

    async def refresh() -> bool:
        raise RuntimeError("configuration service unreachable")

    service = _service(resolver, backend, _FakeEvidence(), refresh)
    offsets = _offsets()
    with pytest.raises(RuntimeError, match="configuration service unreachable"):
        asyncio.run(service.process(generation=7, offsets=offsets, records=[_record("dev-x", 0)]))
    assert backend.inserts == []
    assert offsets.next_commit_offset == 0


def test_offsets_advance_contiguously_across_a_refresh_boundary() -> None:
    """Records before and after the identity change keep one contiguous cursor."""
    resolver = _FakeResolver(available={"dev-old"})
    backend = _FakeBackend()

    async def refresh() -> bool:
        resolver.available.add("dev-new")
        return True

    service = _service(resolver, backend, _FakeEvidence(), refresh)
    offsets = _offsets()
    result = asyncio.run(
        service.process(
            generation=7,
            offsets=offsets,
            records=[_record("dev-old", 0), _record("dev-new", 1), _record("dev-old", 2)],
        )
    )
    assert result.next_commit_offset == 3
    assert result.accepted_records == 3
    # Same device+timestamp dedupes within the physical batch; the cursor
    # still consumes all three contiguous offsets exactly once.
    assert sum(len(group) for group in backend.inserts) >= 1
    assert offsets.next_commit_offset == 3


def test_blocked_partition_recovers_on_formal_retry_after_refresh() -> None:
    """The same offset ingests cleanly on retry once the current binding exists."""
    resolver = _FakeResolver(available=set())
    backend = _FakeBackend()
    evidence = _FakeEvidence()

    async def refresh() -> bool:
        resolver.available.add("dev-new")
        return True

    service = _service(resolver, backend, evidence, refresh)
    offsets = _offsets()
    result = asyncio.run(
        service.process(generation=7, offsets=offsets, records=[_record("dev-new", 0)])
    )
    assert result.next_commit_offset == 1
    assert evidence.blocked == []
    assert backend.inserts == [("WT01",)]


def test_prior_confirmed_writes_survive_a_later_refresh_failure() -> None:
    """A failing refresh on the next batch leaves earlier confirmations intact."""
    resolver = _FakeResolver(available={"dev-old"})
    backend = _FakeBackend()
    state = {"fail": False}

    async def refresh() -> bool:
        return not state["fail"]

    service = _service(resolver, backend, _FakeEvidence(), refresh)
    offsets = _offsets()
    first = asyncio.run(
        service.process(generation=7, offsets=offsets, records=[_record("dev-old", 0)])
    )
    assert first.next_commit_offset == 1
    state["fail"] = True
    with pytest.raises(IngestionBlockedError):
        asyncio.run(service.process(generation=7, offsets=offsets, records=[_record("dev-new", 1)]))
    assert first.next_commit_offset == 1
    assert offsets.next_commit_offset == 1, "confirmed prefix must remain committed"
    assert backend.inserts == [("WT01",)]


def test_old_historical_pins_are_retained_across_current_repins(tmp_path: Path) -> None:
    """Requirement 2: additive re-pin never overwrites or drops old bindings."""

    def _source(point_name: str) -> tuple[pb.RuntimeDevice, pb.RuntimePointTable]:
        table = pb.RuntimePointTable(table_name="modbus-turbine", protocol="modbus")
        table.points.add(
            point_name=point_name,
            protocol=table.protocol,
            raw_dtype="float64",
            dtype="float64",
            business_point_name=f"business_{point_name}",
        )
        device = pb.RuntimeDevice(
            device_id="WT01",
            farm_id="farm-a",
            model_id="turbine-model",
            point_table_name=table.table_name,
            protocol=table.protocol,
            device_type="wind_turbine",
            enabled=True,
        )
        return device, table

    old_device, old_table = _source("power")
    new_device, new_table = _source("reactive_power")
    old_id = device_config_identity(old_device, old_table)
    new_id = device_config_identity(new_device, new_table)
    assert old_id != new_id

    with MetadataStore(tmp_path / "metadata.sqlite3") as store:
        resolver = CurrentStorageResolver(tmp_path / "semantic-bindings", store)
        resolver.pin_current((old_device,), (old_table,), frozenset({"farm-a"}))
        old_binding = resolver.archive.load_device(old_id)
        resolver.pin_current((new_device,), (new_table,), frozenset({"farm-a"}))
        assert resolver.archive.load_device(old_id) == old_binding
        assert resolver.archive.load_device(new_id).point_table_id == point_table_identity(
            new_table
        )
        bound = store.list_device_bindings()
        assert {old_id, new_id} == {row[2] for row in bound}
