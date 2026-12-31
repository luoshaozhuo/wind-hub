"""Reliable Kafka binary device-level Storage ingestion.

A Kafka message is one complete logical device row. All writes are ordered by
partition offset; only fully successful durable STMT2 operations confirm offsets.
No per-point reads, merges, or time-alignment take place here.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import NoReturn, Protocol

from core.domain.kafka_wire import WideIdentity
from core.domain.ordered_record import OrderedRecord, Route, UnknownDeliveryError
from storage_service.application.config import TypeMapping
from storage_service.application.ingestion_contract import (
    ConfigHistoryUnavailableError,
    IngestionBlockedError,
    IngestResult,
    KafkaRecord,
    WriteNotStartedError,
)
from storage_service.application.metrics import StorageRuntimeMetrics
from storage_service.application.offsets import PartitionOffsets
from storage_service.domain.errors import TDengineSchemaConflictError
from storage_service.domain.wide_record import WideRecord
from storage_service.domain.wide_row import bind_wide_row
from storage_service.domain.wide_schema import WideSchema


class WideSchemaResolver(Protocol):
    @property
    def routes(self) -> dict[str, tuple[Route, ...]]: ...

    async def resolve_wide_schema(
        self,
        record: WideIdentity,
        *,
        type_mapping: TypeMapping,
        max_row_bytes: int,
    ) -> WideSchema: ...

    def wide_device_type(self, identity: WideIdentity) -> str: ...


class WideBackend(Protocol):
    async def ensure_wide_table(
        self,
        schema: WideSchema,
        *,
        wind_farm_id: str,
        device_id: str,
        device_type: str,
    ) -> None: ...

    async def insert_wide_batch(
        self,
        schema: WideSchema,
        records: Sequence[WideRecord],
    ) -> None: ...


class BlockedRecordEvidence(Protocol):
    def reserve_kafka_records(
        self, records: list[tuple[str, bytes, str, int, int]]
    ) -> int | None: ...

    def block_partition(
        self, topic: str, partition: int, offset: int, reason: str, payload: bytes
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class _Validated:
    source: KafkaRecord
    content: bytes
    record_id: str
    row: WideRecord
    schema: WideSchema
    device_type: str


class WideIngestionService:
    """One Kafka partition processes complete rows in strictly increasing offset order."""

    def __init__(
        self,
        *,
        storage: WideBackend,
        resolver: WideSchemaResolver,
        evidence: BlockedRecordEvidence,
        metrics: StorageRuntimeMetrics,
        allowed_wind_farms: frozenset[str],
        type_mapping: TypeMapping,
        max_batch_rows: int,
        max_batch_bytes: int,
        max_row_bytes: int = 65536,
        writer_count: int = 1,
        refresh_semantics: Callable[[], Awaitable[bool]] | None = None,
    ) -> None:
        if (
            not allowed_wind_farms
            or not 1 <= max_batch_rows <= 2000
            or not 4096 <= max_batch_bytes <= 8388608
            or max_row_bytes < 1024
            or type(writer_count) is not int
            or not 1 <= writer_count <= 32
        ):
            raise ValueError("wide ingestion requires bounded authorized resources")
        self._storage = storage
        self._resolver = resolver
        self._evidence = evidence
        self._metrics = metrics
        self._allowed_wind_farms = allowed_wind_farms
        self._mapping = type_mapping
        self._max_rows = max_batch_rows
        self._max_bytes = max_batch_bytes
        self._max_row_bytes = max_row_bytes
        self._write_permits = asyncio.Semaphore(writer_count)
        self._refresh_semantics = refresh_semantics

    def _block(self, record: KafkaRecord, reason: str) -> NoReturn:
        self._evidence.block_partition(
            record.topic, record.partition, record.offset, reason, record.value
        )
        raise IngestionBlockedError(
            f"Kafka device-wide partition blocked at "
            f"{record.topic}:{record.partition}:{record.offset}"
        )

    async def _resolve(
        self,
        source: KafkaRecord,
        parsed: OrderedRecord,
        bindings: dict[WideIdentity, tuple[WideSchema, str]],
    ) -> _Validated:
        identity = parsed.identity
        if identity.wind_farm_id not in self._allowed_wind_farms:
            raise ValueError("Kafka wind farm is not authorized for Storage")
        resolved = bindings.get(identity)
        if resolved is None:
            resolved = await self._load_binding(identity, bindings)
            bindings[identity] = resolved
        schema, device_type = resolved
        row = WideRecord.from_ordered(parsed, schema.point_ids)
        bind_wide_row(row, schema)
        return _Validated(source, parsed.body, parsed.record_id, row, schema, device_type)

    async def _load_binding(
        self, identity: WideIdentity, bindings: dict[WideIdentity, tuple[WideSchema, str]]
    ) -> tuple[WideSchema, str]:
        try:
            schema = await self._resolver.resolve_wide_schema(
                identity, type_mapping=self._mapping, max_row_bytes=self._max_row_bytes
            )
        except ConfigHistoryUnavailableError:
            bindings.clear()
            # Only current Configuration can supply a new immutable binding.
            # No guessed schema or latest-version fallback is permitted.
            if self._refresh_semantics is None or not await self._refresh_semantics():
                raise
            schema = await self._resolver.resolve_wide_schema(
                identity, type_mapping=self._mapping, max_row_bytes=self._max_row_bytes
            )
        return schema, self._resolver.wide_device_type(identity)

    async def _flush(
        self,
        pending: Sequence[_Validated],
        *,
        offsets: PartitionOffsets,
        generation: int,
    ) -> int:
        """Batch interleaved device rows while preserving partition offset order.

        No offset becomes confirmed until every grouped write has returned
        successfully. A partial write therefore replays the entire prefix.
        """
        # Reserve the entire immutable identity set in one durable transaction,
        # outside the event loop. No SQLite fsync is run per Kafka record.
        # These reservations never constitute a TDengine success or Offset ACK.
        identity_batch = [
            (
                entry.record_id,
                entry.content,
                entry.source.topic,
                entry.source.partition,
                entry.source.offset,
            )
            for entry in pending
        ]
        try:
            conflicting_index = await asyncio.to_thread(
                self._evidence.reserve_kafka_records, identity_batch
            )
        except ValueError as exc:
            self._block(pending[0].source, f"KAFKA_RECORD_ID_INVALID: {exc}")
        if conflicting_index is not None:
            conflict = pending[conflicting_index]
            self._block(
                conflict.source,
                f"KAFKA_RECORD_ID_CONFLICT: immutable identity {conflict.record_id}",
            )

        groups: dict[tuple[str, str], list[_Validated]] = {}
        for entry in pending:
            key = (entry.row.wind_farm_id, entry.schema.fingerprint)
            groups.setdefault(key, []).append(entry)

        async def persist_group(group: list[_Validated]) -> tuple[int, int]:
            # One STMT2 execute can bind multiple verified subtables belonging
            # to the same immutable physical schema and database.
            async with self._write_permits:
                first = group[0]
                devices: dict[str, _Validated] = {}
                # Same record_id/different bytes was fenced durably before I/O.
                # Different records sharing a physical device/time key follow
                # the later offset in the same partition, as required by §8.4.
                latest_by_device_time: dict[tuple[str, int], tuple[int, WideRecord]] = {}
                for position, entry in enumerate(group):
                    prior = devices.setdefault(entry.row.device_id, entry)
                    if prior.device_type != entry.device_type:
                        raise TDengineSchemaConflictError(
                            "device type changed within one immutable wide batch"
                        )
                    row_key = (entry.row.device_id, entry.row.sample_time_us)
                    latest_by_device_time[row_key] = (position, entry.row)
                for identity in devices.values():
                    await self._storage.ensure_wide_table(
                        first.schema,
                        wind_farm_id=identity.row.wind_farm_id,
                        device_id=identity.row.device_id,
                        device_type=identity.device_type,
                    )
                ordered = tuple(latest_by_device_time[k][1] for k in sorted(latest_by_device_time))
                # 单个 Kafka 批次也可跨多个 STMT2 操作。最后一段确认后才能推进位点。
                limit = min(self._max_rows, self._max_bytes // first.schema.declared_row_bytes)
                for start in range(0, len(ordered), limit):
                    await self._storage.insert_wide_batch(
                        first.schema, ordered[start : start + limit]
                    )
                return len(ordered), len(first.schema.columns)

        # Await every in-flight physical write even if one fails. Canceling
        # sibling STMT2 operations would create additional UNKNOWN outcomes.
        results = await asyncio.gather(
            *(persist_group(group) for group in groups.values()),
            return_exceptions=True,
        )
        errors = [result for result in results if isinstance(result, BaseException)]
        if errors:
            # An uncertain write takes precedence over a deterministic schema
            # failure elsewhere in the same physical batch: no offsets commit.
            uncertain = next(
                (
                    error
                    for error in errors
                    if isinstance(error, RuntimeError | TimeoutError | OSError)
                    and not isinstance(error, TDengineSchemaConflictError | WriteNotStartedError)
                ),
                None,
            )
            if uncertain is not None:
                self._metrics.record_unknown()
                self._block(
                    pending[0].source,
                    f"TDENGINE_WIDE_IO_UNKNOWN: {type(uncertain).__name__}",
                )
            raise errors[0]

        # Commit no source offset until ALL physical groups have persisted.
        for offset in dict.fromkeys(entry.source.offset for entry in pending):
            offsets.confirm(generation=generation, offset=offset)
        for result in results:
            if not isinstance(result, tuple):
                raise RuntimeError("wide batch returned an invalid physical result")
            rows, width = result
            self._metrics.record_wide_persisted(rows=rows, points_per_row=width)
        return len(pending)

    async def process(
        self,
        *,
        generation: int,
        offsets: PartitionOffsets,
        records: Sequence[KafkaRecord],
    ) -> IngestResult:
        pending: list[_Validated] = []
        bindings: dict[WideIdentity, tuple[WideSchema, str]] = {}
        pending_bytes = 0
        pending_physical_bytes = 0
        accepted = 0
        loop = asyncio.get_running_loop()
        resume_at = loop.time() + 0.004
        for source in records:
            # A resolver may complete synchronously for every row. Give the
            # consumer heartbeat a turn without flushing or confirming a prefix.
            if pending and loop.time() >= resume_at:
                await asyncio.sleep(0)
                resume_at = loop.time() + 0.004
            if source.partition != offsets.partition:
                raise ValueError("Kafka record belongs to a different partition")
            if pending and (
                len(pending) >= self._max_rows
                or pending_bytes + len(source.value) > self._max_bytes
            ):
                accepted += await self._flush(pending, offsets=offsets, generation=generation)
                pending.clear()
                bindings.clear()
                pending_bytes = 0
                pending_physical_bytes = 0
            offsets.observe(generation=generation, offset=source.offset)
            if len(source.value) > self._max_bytes:
                self._block(source, "KAFKA_WIDE_RECORD_EXCEEDS_BATCH_BUDGET")
            try:
                if source.key is not None:
                    raise ValueError("显式分区批次不携带 Kafka 键")
                try:
                    members = OrderedRecord.decode_batch(
                        source.value, self._resolver.routes, source.partition
                    )
                except UnknownDeliveryError:
                    if self._refresh_semantics is None or not await self._refresh_semantics():
                        raise
                    bindings.clear()
                    members = OrderedRecord.decode_batch(
                        source.value, self._resolver.routes, source.partition
                    )
                validated = [await self._resolve(source, item, bindings) for item in members]
            except (ConfigHistoryUnavailableError, ValueError, TypeError, KeyError) as exc:
                if pending:
                    accepted += await self._flush(pending, offsets=offsets, generation=generation)
                self._block(source, f"WIDE_RECORD_INVALID: {exc}")
            # Kafka payload size is not the STMT2 in-memory column budget.
            # Use the worst-case physical width from the pinned TDengine schema.
            row_bytes = sum(item.schema.declared_row_bytes for item in validated)
            if any(item.schema.declared_row_bytes > self._max_bytes for item in validated):
                if pending:
                    accepted += await self._flush(pending, offsets=offsets, generation=generation)
                self._block(source, "TDENGINE_WIDE_ROW_EXCEEDS_BATCH_BUDGET")
            if pending and (
                pending_physical_bytes + row_bytes > self._max_bytes
                or len(pending) + len(validated) > self._max_rows
            ):
                accepted += await self._flush(pending, offsets=offsets, generation=generation)
                pending.clear()
                bindings.clear()
                pending_bytes = 0
                pending_physical_bytes = 0
            pending.extend(validated)
            pending_bytes += len(source.value)
            pending_physical_bytes += row_bytes
        if pending:
            accepted += await self._flush(pending, offsets=offsets, generation=generation)
        return IngestResult(
            next_commit_offset=offsets.next_commit_offset,
            accepted_records=accepted,
            replayed_records=0,
        )
