"""Wide history metrics track active work and release leases after errors."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from storage_service.application.wide_query import (
    WideCursorCodec,
    WideHistoryFilter,
    WideHistoryQueryService,
)
from storage_service.domain.wide_record import WideDataLevel
from storage_service.domain.wide_schema import PhysicalPoint, WideSchema
from tests.support.semantic_identity import synthetic_point_table_id


def _schema() -> WideSchema:
    return WideSchema.build(
        point_table_id=synthetic_point_table_id("point_table_wtg_v1.0.0"),
        data_level=WideDataLevel.PROTOCOL,
        points=(PhysicalPoint("power", "INT"),),
        max_row_bytes=65536,
    )


def _request() -> WideHistoryFilter:
    return WideHistoryFilter(
        wind_farm_id="farm-a",
        device_id="wtg001",
        device_config_id="device_farm_v1.0.0",
        data_level=WideDataLevel.PROTOCOL,
        start_time_us=1,
        end_time_us=2_000_000,
        point_ids=("power",),
        limit=10,
    )


@pytest.mark.asyncio
async def test_wide_query_reports_inflight_and_releases_slot() -> None:
    entered = asyncio.Event()
    release = asyncio.Event()

    async def block_verification(*args: object, **kwargs: object) -> None:
        entered.set()
        await release.wait()

    backend = Mock()
    backend.verify_existing_wide_table = AsyncMock(side_effect=block_verification)
    backend.fetch_wide_history = AsyncMock(return_value=())
    service = WideHistoryQueryService(backend=backend, codec=WideCursorCodec(b"x" * 32))
    task = asyncio.create_task(
        service.query(schema=_schema(), filter_=_request(), device_type="wind")
    )
    try:
        await asyncio.wait_for(entered.wait(), timeout=2)
        assert service.active_queries == 1
    finally:
        release.set()
    page = await task
    assert page.complete
    assert service.active_queries == 0


@pytest.mark.asyncio
async def test_wide_query_error_releases_active_count() -> None:
    backend = Mock()
    backend.verify_existing_wide_table = AsyncMock(return_value=None)
    backend.fetch_wide_history = AsyncMock(side_effect=RuntimeError("backend unavailable"))
    service = WideHistoryQueryService(backend=backend, codec=WideCursorCodec(b"x" * 32))
    with pytest.raises(RuntimeError, match="backend unavailable"):
        await service.query(schema=_schema(), filter_=_request(), device_type="wind")
    assert service.active_queries == 0


@pytest.mark.asyncio
async def test_cancellation_and_timeout_release_the_only_query_slot() -> None:
    entered = asyncio.Event()
    gate = asyncio.Event()

    async def hold(*args: object, **kwargs: object) -> None:
        entered.set()
        await gate.wait()

    backend = Mock()
    backend.verify_existing_wide_table = AsyncMock(side_effect=hold)
    backend.fetch_wide_history = AsyncMock(return_value=())
    service = WideHistoryQueryService(
        backend=backend, codec=WideCursorCodec(b"x" * 32), max_concurrent=1, timeout_ms=500
    )

    async def read() -> None:
        await service.query(schema=_schema(), filter_=_request(), device_type="wind")

    first = asyncio.create_task(read())
    try:
        await asyncio.wait_for(entered.wait(), 2)
        queued = asyncio.create_task(read())
        await asyncio.sleep(0)
        queued.cancel()
        with pytest.raises(asyncio.CancelledError):
            await queued
        assert service.active_queries == 1
        assert backend.verify_existing_wide_table.await_count == 1
    finally:
        first.cancel()
        await asyncio.gather(first, return_exceptions=True)
    assert service.active_queries == 0
    with pytest.raises(TimeoutError):
        await read()
    assert service.active_queries == 0
    backend.fetch_wide_history.assert_not_awaited()
    gate.set()
    await asyncio.wait_for(read(), 2)
    backend.fetch_wide_history.assert_awaited_once()
    assert service.active_queries == 0
