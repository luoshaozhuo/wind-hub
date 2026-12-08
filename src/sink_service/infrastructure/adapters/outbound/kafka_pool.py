"""One Kafka producer and settlement owner per physical Sink target."""

from __future__ import annotations

import asyncio

from sink_service.application.delivery_point import DeliveryPoint
from sink_service.application.realtime import BatchOutcome
from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput


class SharedKafkaOutput:
    """Process-local target lease; never close while another Delivery uses it."""

    def __init__(self, writer: KafkaOutput) -> None:
        self._writer = writer
        self._lock = asyncio.Lock()
        self._references = 0

    def handle(self) -> KafkaDeliveryHandle:
        return KafkaDeliveryHandle(self)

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
        return await self._writer.write_batch(samples)

    async def write_encoded_batch(
        self, payloads: tuple[bytes, ...], *, key: bytes, stripe: int
    ) -> BatchOutcome:
        if self._references <= 0:
            raise RuntimeError("Kafka producer is not acquired")
        return await self._writer.write_encoded_batch(
            payloads, key=key, stripe=stripe
        )


class KafkaDeliveryHandle:
    """Independent lifecycle per Delivery, shared native producer and device locks."""

    def __init__(self, shared: SharedKafkaOutput) -> None:
        self._shared = shared
        self._open = False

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
        return await self._shared.write_encoded_batch(
            payloads, key=key, stripe=stripe
        )
