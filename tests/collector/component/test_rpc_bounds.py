"""Current Collector RPC deadlines and declared protocol-error mapping."""

from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from typing import Any, cast

import grpc
import pytest

from collector.infrastructure.adapters.inbound.grpc.current_service import CollectorCurrentRpc
from contracts import collector_pb2 as pb
from core.application.errors import ProtocolError
from core.domain import PointAccess

pytestmark = [pytest.mark.component, pytest.mark.asyncio]

IEC_POINT_TABLE = SimpleNamespace(
    protocol=SimpleNamespace(name="iec104"),
    points={"meas_power": SimpleNamespace(access=PointAccess.READ, point_id="meas_power")},
)
IEC_PLAN = SimpleNamespace(point_table=IEC_POINT_TABLE, task_id="task-iec")


class _AbortError(Exception):
    def __init__(self, code: grpc.StatusCode, details: str) -> None:
        super().__init__(details)
        self.code = code
        self.details = details


class _FakeContext:
    async def abort(self, code: grpc.StatusCode, details: str) -> None:
        raise _AbortError(code, details)


class _SlowInterrogationWorker:
    timeout = 0.2
    plan = IEC_PLAN

    def __init__(self) -> None:
        self.pending: list[asyncio.Task[None]] = []

    def submit_interrogation(self, request: Any) -> asyncio.Task[None]:
        async def hang() -> None:
            await asyncio.sleep(30)

        task = asyncio.create_task(hang())
        self.pending.append(task)
        return task

    async def cleanup(self) -> None:
        for task in self.pending:
            task.cancel()
        await asyncio.gather(*self.pending, return_exceptions=True)


class _FailingReadWorker:
    timeout = 5.0
    plan = IEC_PLAN

    def submit_read(self, point_ids: tuple[str, ...]) -> asyncio.Task[Any]:
        async def fail() -> Any:
            raise ProtocolError("protocol returned an unrequested point")

        return asyncio.create_task(fail())


class _Acquisition:
    def __init__(self, worker: Any) -> None:
        self.workers = {("iec104-1", "task-iec"): worker}


def _rpc(worker: Any) -> CollectorCurrentRpc:
    return CollectorCurrentRpc(
        cast(Any, None), cast(Any, _Acquisition(worker)), cast(Any, None)
    )


async def test_interrogation_timeout_defaults_to_worker_limit() -> None:
    worker = _SlowInterrogationWorker()
    try:
        started = time.monotonic()
        reply = await _rpc(worker).InterrogateDevice(
            pb.InterrogateDeviceRequest(device_id="iec104-1"), cast(Any, _FakeContext())
        )
        assert time.monotonic() - started < 2.0
        assert reply.status == "UNKNOWN"
        assert reply.error_code == "TIMEOUT_UNCONFIRMED"
        assert list(reply.missing_point_ids) == ["meas_power"]
    finally:
        await worker.cleanup()


async def test_explicit_interrogation_timeout_is_capped() -> None:
    worker = _SlowInterrogationWorker()
    try:
        started = time.monotonic()
        reply = await _rpc(worker).InterrogateDevice(
            pb.InterrogateDeviceRequest(device_id="iec104-1", timeout_ms=60_000),
            cast(Any, _FakeContext()),
        )
        assert time.monotonic() - started < 2.0
        assert reply.status == "UNKNOWN"
    finally:
        await worker.cleanup()


async def test_protocol_error_maps_to_declared_grpc_status() -> None:
    rpc = _rpc(_FailingReadWorker())
    with pytest.raises(_AbortError) as error:
        await rpc.ReadPoints(
            pb.ReadPointsRequest(device_id="iec104-1", point_ids=["meas_power"]),
            cast(Any, _FakeContext()),
        )
    assert error.value.code == grpc.StatusCode.FAILED_PRECONDITION
