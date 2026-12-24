"""Reliable source message boundary independent of JetStream client objects."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from contracts.sample_batch import SampleBatch, SampleItem
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.domain.value_objects.outcome import BatchOutcome


@dataclass(frozen=True, slots=True)
class SourceMetadata:
    num_pending: int
    num_delivered: int
    timestamp: datetime
    stream_sequence: int = 0


class ReliableMessagePort(Protocol):
    @property
    def data(self) -> bytes: ...
    @property
    def subject(self) -> str: ...
    @property
    def metadata(self) -> SourceMetadata: ...

    async def ack(self, timeout: float) -> None: ...
    async def retry(self, delay: float) -> None: ...
    async def extend(self) -> None: ...


class ReliableOutput(Protocol):
    async def topic_identity(self) -> tuple[str, str]: ...
    async def open(self) -> None: ...
    async def close(self) -> None: ...
    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome: ...
    async def write_encoded_batch(
        self, payloads: tuple[bytes, ...], *, key: bytes, stripe: int
    ) -> BatchOutcome: ...


class ReliableIO(Protocol):
    async def _fetch_messages(self) -> list[ReliableMessagePort]: ...

    async def _dead_letter(
        self, message: ReliableMessagePort, reason: str, *, sample: DeliveryPoint | None = None
    ) -> None: ...

    async def _check_capacity(self) -> None: ...

    async def _encode_kafka_wide(
        self, batch: SampleBatch, items: tuple[SampleItem, ...]
    ) -> tuple[bytes, ...]: ...
