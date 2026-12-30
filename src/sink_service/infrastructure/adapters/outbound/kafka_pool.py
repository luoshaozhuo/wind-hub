"""One Kafka producer and settlement owner per physical Sink target."""

from __future__ import annotations

import asyncio
import time

from core.application import records
from core.configuration.run_records import identity
from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.output_quota import OutputQuota
from sink_service.application.ports.reliable import ReliableOutput
from sink_service.domain.value_objects.outcome import BatchOutcome


class SharedKafkaOutput:
    """Process-local target lease; never close while another Delivery uses it."""

    def __init__(
        self,
        writer: ReliableOutput,
        *,
        quota: OutputQuota | None = None,
        sink_id: str = "",
    ) -> None:
        self._writer = writer
        self._quota = quota
        self._sink_id = sink_id
        self._lock = asyncio.Lock()
        self._references = 0

    def handle(self) -> KafkaDeliveryHandle:
        return KafkaDeliveryHandle(self)

    async def topic_identity(self) -> tuple[str, str]:
        if self._references <= 0:
            raise RuntimeError("Kafka producer is not acquired")
        return await self._writer.topic_identity()

    async def acquire(self) -> None:
        async with self._lock:
            if self._references == 0:
                await self._writer.open()
            self._references += 1

    async def release(self) -> None:
        async with self._lock:
            if self._references <= 0:
                raise RuntimeError("Kafka output ownership underflow")
            if self._references == 1:
                # May wait for real native broker Futures. On failure do not
                # advertise a released resource or permit another owner.
                await asyncio.shield(self._writer.close())
            self._references -= 1

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        if self._references <= 0:
            raise RuntimeError("Kafka producer is not acquired")
        if self._quota is None:
            return await self._writer.write_batch(samples)
        return await self._quota.run(self._sink_id, lambda: self._writer.write_batch(samples))

    async def write_encoded_batch(
        self, payloads: tuple[bytes, ...], *, key: bytes, stripe: int
    ) -> BatchOutcome:
        begin = time.monotonic_ns()
        at = time.time_ns() // 1000
        outcome = await self._forward(payloads, key=key, stripe=stripe)
        if records.enabled():
            records.capture(
                lambda target: target.submit(
                    at,
                    (
                        identity(key.hex(), 31),
                        identity(self._sink_id, 31),
                        len(payloads),
                        int(not outcome.error),
                        (time.monotonic_ns() - begin) // 1000,
                    ),
                )
            )
        return outcome

    async def _forward(
        self, payloads: tuple[bytes, ...], *, key: bytes, stripe: int
    ) -> BatchOutcome:
        if self._references <= 0:
            raise RuntimeError("Kafka producer is not acquired")
        if self._quota is None:
            return await self._writer.write_encoded_batch(payloads, key=key, stripe=stripe)
        return await self._quota.run(
            self._sink_id,
            lambda: self._writer.write_encoded_batch(payloads, key=key, stripe=stripe),
            on_frozen=lambda: BatchOutcome((), (), "Kafka shutdown before quota admission"),
        )


class KafkaDeliveryHandle:
    """Independent lifecycle per Delivery, shared native producer and device locks."""

    def __init__(self, shared: SharedKafkaOutput) -> None:
        self._shared = shared
        self._open = False

    async def topic_identity(self) -> tuple[str, str]:
        if not self._open:
            raise RuntimeError("Kafka Delivery is stopped")
        return await self._shared.topic_identity()

    async def open(self) -> None:
        if not self._open:
            await self._shared.acquire()
            self._open = True

    async def close(self) -> None:
        if self._open:
            await self._shared.release()
            self._open = False

    async def write_batch(self, samples: tuple[DeliveryPoint, ...]) -> BatchOutcome:
        if not self._open:
            raise RuntimeError("Kafka Delivery is stopped")
        return await self._shared.write_batch(samples)

    async def write_encoded_batch(
        self, payloads: tuple[bytes, ...], *, key: bytes, stripe: int
    ) -> BatchOutcome:
        if not self._open:
            raise RuntimeError("Kafka Delivery is stopped")
        return await self._shared.write_encoded_batch(payloads, key=key, stripe=stripe)
