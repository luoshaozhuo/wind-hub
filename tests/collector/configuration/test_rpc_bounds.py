"""Current Collector RPC deadlines and declared protocol-error mapping."""

from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from typing import Any, cast

import grpc
import pytest

from collector.infrastructure.adapters.inbound.grpc.service import (
    CollectorCommonService,
    CollectorRpcService,
)
from contracts import collector_pb2 as pb
from core.application.errors import ProtocolError
from core.domain import PointAccess

pytestmark = [pytest.mark.unit, pytest.mark.functional]

IEC_POINT_TABLE = SimpleNamespace(
    protocol=SimpleNamespace(name="iec104"),
    points={"meas_power": SimpleNamespace(access=PointAccess.READ, point_id="meas_power")},
)
IEC_PLAN = SimpleNamespace(
    point_table=IEC_POINT_TABLE,
    task_id="task-iec",
    device=SimpleNamespace(
        device_id="iec104-1",
        endpoint=SimpleNamespace(host="127.0.0.1", port=2404),
    ),
)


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

    async def interrogate(self, request: Any, *, deadline: float) -> None:
        async def hang() -> None:
            await asyncio.sleep(30)

        task = asyncio.create_task(hang())
        self.pending.append(task)
        await task

    async def cleanup(self) -> None:
        for task in self.pending:
            task.cancel()
        await asyncio.gather(*self.pending, return_exceptions=True)


class _FailingReadWorker:
    timeout = 5.0
    plan = IEC_PLAN
    actual_state = "RUNNING"
    applied_revision = "a" * 64

    async def read(self, point_ids: tuple[str, ...], *, deadline: float) -> Any:
        raise ProtocolError("protocol returned an unrequested point")


class _Acquisition:
    def __init__(self, worker: Any) -> None:
        self.workers = {("iec104-1", "task-iec"): worker}


def _rpc(worker: Any) -> CollectorRpcService:
    return CollectorRpcService(cast(Any, None), cast(Any, _Acquisition(worker)), cast(Any, None))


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


# Every method the Collector registers must be advertised by GetCapabilities so
# a client can discover the real control surface (design 7.2.4, 7.3).
_REGISTERED_RPC_NAMES = frozenset(
    {
        "GetServiceInfo",
        "GetServiceStatus",
        "GetCapabilities",
        "GetMetrics",
        "GetEvents",
        "Diagnose",
        "GetConfig",
        "ReloadConfig",
        "Watch",
        "ListDevices",
        "GetDevice",
        "ListPoints",
        "GetPoint",
        "ReadPoints",
        "ListTasks",
        "GetTask",
        "StartTask",
        "StopTask",
        "GetPublishingStatus",
        "InterrogateDevice",
    }
)


async def test_capabilities_advertise_every_registered_method() -> None:
    from contracts import common_pb2 as common

    service = CollectorCommonService(
        "collector-svc",
        cast(Any, None),
        cast(Any, _Acquisition(_SlowInterrogationWorker())),
        cast(Any, None),
        cast(Any, None),
    )
    reply = await service.GetCapabilities(common.Empty(), cast(Any, _FakeContext()))
    assert set(reply.rpc_names) == _REGISTERED_RPC_NAMES
    assert "StartTask" in reply.rpc_names
    assert "StopTask" in reply.rpc_names


class _TaskManager:
    def __init__(self) -> None:
        self.current = SimpleNamespace(
            source=SimpleNamespace(
                config=SimpleNamespace(
                    collector=SimpleNamespace(tasks=[SimpleNamespace(id="task-iec")])
                )
            )
        )


class _IntentAcquisition:
    def __init__(self, worker: Any) -> None:
        self.workers = {("iec104-1", "task-iec"): worker}

    @staticmethod
    def task_intent(task_id: str) -> str:
        return "START"

    @staticmethod
    def task_revision(task_id: str) -> str:
        return "1"


async def test_invalid_pagination_token_is_invalid_argument() -> None:
    """An opaque cursor the service cannot parse must not surface as UNKNOWN."""
    worker = _FailingReadWorker()
    rpc = CollectorRpcService(
        cast(Any, _TaskManager()), cast(Any, _IntentAcquisition(worker)), cast(Any, None)
    )
    with pytest.raises(_AbortError) as devices:
        await rpc.ListDevices(
            pb.ListDevicesRequest(page_token="not-a-cursor"), cast(Any, _FakeContext())
        )
    assert devices.value.code == grpc.StatusCode.INVALID_ARGUMENT
    with pytest.raises(_AbortError) as tasks:
        await rpc.ListTasks(
            pb.ListTasksRequest(page_token="not-a-cursor"), cast(Any, _FakeContext())
        )
    assert tasks.value.code == grpc.StatusCode.INVALID_ARGUMENT


async def test_list_points_encodes_only_requested_page(monkeypatch: pytest.MonkeyPatch) -> None:
    from contracts import common_pb2 as common

    worker = SimpleNamespace(
        plan=SimpleNamespace(
            point_table=SimpleNamespace(points={"p3": None, "p1": None, "p2": None})
        )
    )
    rpc = _rpc(worker)
    encoded: list[str] = []

    def encode(owner: Any, name: str) -> common.PointMetadata:
        assert owner is worker
        encoded.append(name)
        return common.PointMetadata(point_id=name)

    monkeypatch.setattr(rpc, "_point", encode)
    page = await rpc.ListPoints(
        pb.ListPointsRequest(device_id="iec104-1", page_size=1, page_token="1"),
        cast(Any, _FakeContext()),
    )
    assert encoded == ["p2"]
    assert page.next_page_token == "2"
