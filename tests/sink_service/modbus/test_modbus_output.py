"""Physical Modbus TCP outlet semantics verified through a real Modbus client.

The Sink ``ModbusOutput`` adapter starts a real pymodbus TCP server; every
assertion here reads or writes through ``AsyncModbusTcpClient`` — never a mock.
"""

from __future__ import annotations

import asyncio
import struct
from datetime import UTC, datetime, timedelta

import pytest
from pymodbus.client import AsyncModbusTcpClient
from pymodbus.pdu import ExceptionResponse

from sink_service.domain.services.reliable_policy import classify_settlement
from sink_service.infrastructure.adapters.outbound.realtime_adapters import ModbusOutput
from tests.industrial_gateway.protocol_helpers import free_port
from tests.sink_service.modbus.modbus_dto import (
    COLLECTOR,
    DEVICE,
    FARM,
    UNIT,
    sample,
)

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.modbus]

POINTS = (
    (FARM, COLLECTOR, DEVICE, "p1"),
    (FARM, COLLECTOR, DEVICE, "p2"),
)
VALUE_START = 0
QUALITY_START = 100


def _words(value: float) -> tuple[int, int]:
    return struct.unpack(">HH", struct.pack(">f", value))


class _Link:
    """One real ModbusOutput server plus one real connected client."""

    def __init__(self, port: int | None = None) -> None:
        self.port = port or free_port()
        self.output = ModbusOutput(
            host="127.0.0.1",
            port=self.port,
            unit_id=UNIT,
            points=POINTS,
            value_start=VALUE_START,
            quality_start=QUALITY_START,
        )
        self.client: AsyncModbusTcpClient | None = None

    async def __aenter__(self) -> _Link:
        await self.output.open()
        self.client = AsyncModbusTcpClient("127.0.0.1", port=self.port, timeout=5)
        assert await self.client.connect()
        return self

    async def __aexit__(self, *exc: object) -> None:
        assert self.client is not None
        self.client.close()
        await self.output.close()

    async def read(self, address: int, count: int, unit: int = UNIT) -> list[int]:
        assert self.client is not None
        response = await self.client.read_holding_registers(address, count=count, device_id=unit)
        assert not response.isError(), response
        return list(response.registers)  # type: ignore[attr-defined]


async def test_float32be_word_order_quality_codes_and_register_mapping() -> None:
    async with _Link() as link:
        outcome = await link.output.write_batch(
            (sample("p1", -12.5, quality="good"), sample("p2", 3.0, quality="bad"))
        )
        assert outcome.delivered == (0, 1)
        assert outcome.settled == (0, 1)
        assert outcome.error == ""
        assert outcome.successful_attempts == 1
        registers = await link.read(VALUE_START, 4)
        assert registers == [*_words(-12.5), *_words(3.0)]
        assert await link.read(QUALITY_START, 2) == [0, 1]

        outcome = await link.output.write_batch((sample("p1", 2.5, quality="uncertain"),))
        assert outcome.delivered == (0,)
        assert await link.read(VALUE_START, 2) == list(_words(2.5))
        assert await link.read(QUALITY_START, 1) == [2]


async def test_wrong_unit_unmapped_read_and_client_write_are_refused() -> None:
    async with _Link() as link:
        await link.output.write_batch((sample("p1", 1.0),))
        wrong_unit = await link.client.read_holding_registers(  # type: ignore[union-attr]
            VALUE_START, count=1, device_id=UNIT + 1
        )
        assert isinstance(wrong_unit, ExceptionResponse)
        assert wrong_unit.exception_code == 2
        unmapped = await link.client.read_holding_registers(  # type: ignore[union-attr]
            500, count=1, device_id=UNIT
        )
        assert isinstance(unmapped, ExceptionResponse)
        assert unmapped.exception_code == 2
        write = await link.client.write_register(  # type: ignore[union-attr]
            VALUE_START, 123, device_id=UNIT
        )
        assert isinstance(write, ExceptionResponse)
        assert write.exception_code == 1
        assert await link.read(VALUE_START, 2) == list(_words(1.0))


async def test_realtime_updates_replace_earlier_values() -> None:
    async with _Link() as link:
        first = sample("p1", 1.0, sample_id="s1")
        await link.output.write_batch((first,))
        later = sample(
            "p1", -2.75, sample_id="s2", sample_time=first.sample_time + timedelta(seconds=1)
        )
        outcome = await link.output.write_batch((later,))
        assert outcome.delivered == (0,)
        assert await link.read(VALUE_START, 2) == list(_words(-2.75))


async def test_rebuild_unknown_image_after_output_restart() -> None:
    """新实例须重新建立只读镜像。确认丢失后只接受同一身份和内容。"""
    original = sample("p1", 7.5, sample_id="restart", max_staleness_ms=30000)
    async with _Link() as old:
        await old.output.write_batch((original,))
        assert await old.read(VALUE_START, 2) == list(_words(7.5))
    async with _Link(old.port) as fresh:
        blank = await fresh.client.read_holding_registers(VALUE_START, count=2, device_id=UNIT)
        assert blank.isError()
        for _ in range(2):
            replay = await fresh.output.write_batch((original,))
            assert replay.delivered == replay.settled == (0,)
            assert await fresh.read(VALUE_START, 2) == list(_words(7.5))
        conflict = sample("p1", 8.0, sample_id="different", sample_time=original.sample_time)
        rejected = await fresh.output.write_batch((conflict,))
        assert not rejected.delivered and rejected.settled == (0,)
        assert rejected.permanent == (0,) and "conflicting identity" in rejected.error
        assert not rejected.native_unknown and not rejected.successful_attempts
        assert await fresh.read(VALUE_START, 2) == list(_words(7.5))


async def test_duplicate_confirms_only_while_image_is_readable() -> None:
    async with _Link() as link:
        original = sample("p1", 5.0, sample_id="s1", max_staleness_ms=200)
        await link.output.write_batch((original,))
        duplicate = sample(
            "p1", 5.0, sample_id="s1", sample_time=original.sample_time, max_staleness_ms=200
        )
        confirmed = await link.output.write_batch((duplicate,))
        assert confirmed.delivered == (0,)
        await asyncio.sleep(0.3)
        # The image expired with its staleness window; a duplicate now settles
        # without ever being counted as delivered output.
        late_duplicate = sample(
            "p1", 5.0, sample_id="s1", sample_time=original.sample_time, max_staleness_ms=200
        )
        late = await link.output.write_batch((late_duplicate,))
        assert late.delivered == ()
        assert late.settled == (0,)


async def test_out_of_order_sample_never_rolls_back_the_image() -> None:
    async with _Link() as link:
        newest = sample("p1", 9.0, sample_id="s2")
        await link.output.write_batch((newest,))
        stale = sample(
            "p1", 1.0, sample_id="s1", sample_time=newest.sample_time - timedelta(seconds=30)
        )
        outcome = await link.output.write_batch((stale,))
        assert outcome.delivered == ()
        assert outcome.settled == (0,)
        assert outcome.error == ""
        assert await link.read(VALUE_START, 2) == list(_words(9.0))


async def test_conflicting_identity_for_one_sample_time_is_rejected() -> None:
    async with _Link() as link:
        first = sample("p1", 2.0, sample_id="s1")
        await link.output.write_batch((first,))
        conflict = sample("p1", 3.0, sample_id="different", sample_time=first.sample_time)
        outcome = await link.output.write_batch((conflict,))
        assert outcome.delivered == ()
        assert "conflicting identity" in outcome.error
        assert await link.read(VALUE_START, 2) == list(_words(2.0))


async def test_mixed_batch_preserves_confirmed_and_rejected_indexes() -> None:
    async with _Link() as link:
        first = sample("p1", 2.0, sample_id="first", quality="good")
        conflict = sample(
            "p1", 9.0, sample_id="other", sample_time=first.sample_time, quality="bad"
        )
        second = sample("p2", 4.0, sample_id="second", quality="uncertain")
        for batch, delivered, permanent in (
            ((first, conflict, second), (0, 2), (1,)),
            ((conflict, second), (1,), (0,)),
        ):
            outcome = await link.output.write_batch(batch)
            assert outcome.delivered == delivered
            assert outcome.settled == tuple(range(len(batch)))
            assert outcome.permanent == permanent
            decision = classify_settlement(outcome, len(batch), kafka=False)
            assert decision.permanent == permanent and not decision.unresolved
            assert decision.delivered == len(delivered)
            assert "conflicting identity" in outcome.error and not outcome.native_unknown
            assert await link.read(VALUE_START, 4) == [*_words(2.0), *_words(4.0)]
            assert await link.read(QUALITY_START, 2) == [0, 2]


async def test_expired_image_is_not_readable_by_the_client() -> None:
    async with _Link() as link:
        await link.output.write_batch((sample("p1", 4.0, max_staleness_ms=30),))
        assert await link.read(VALUE_START, 2) == list(_words(4.0))
        await asyncio.sleep(0.1)
        response = await link.client.read_holding_registers(  # type: ignore[union-attr]
            VALUE_START, count=2, device_id=UNIT
        )
        assert isinstance(response, ExceptionResponse)
        assert response.exception_code == 2


async def test_stale_on_arrival_sample_settles_without_delivery() -> None:
    async with _Link() as link:
        stale_time = datetime.now(UTC) - timedelta(seconds=30)
        outcome = await link.output.write_batch(
            (sample("p1", 7.0, sample_time=stale_time, max_staleness_ms=1_000),)
        )
        assert outcome.delivered == ()
        assert outcome.settled == (0,)
        response = await link.client.read_holding_registers(  # type: ignore[union-attr]
            VALUE_START, count=2, device_id=UNIT
        )
        assert isinstance(response, ExceptionResponse)


async def test_invalid_quality_and_nonfinite_values_never_corrupt_the_image() -> None:
    async with _Link() as link:
        await link.output.write_batch((sample("p1", 1.5, sample_id="s1"),))
        bad_quality = await link.output.write_batch(
            (sample("p1", 2.0, quality="not_collected", sample_id="s2"),)
        )
        assert bad_quality.delivered == ()
        assert "quality is not representable" in bad_quality.error
        for index, value in enumerate((float("nan"), float("inf"), float("-inf"), True)):
            outcome = await link.output.write_batch(
                (sample("p2", value, sample_id=f"bad-{index}"),)
            )
            assert outcome.delivered == ()
            assert "finite numeric sample" in outcome.error
        assert await link.read(VALUE_START, 2) == list(_words(1.5))
        assert await link.read(QUALITY_START, 1) == [0]


async def test_unmapped_source_point_is_rejected() -> None:
    async with _Link() as link:
        outcome = await link.output.write_batch((sample("unknown", 1.0),))
        assert outcome.delivered == ()
        assert "point not mapped" in outcome.error
