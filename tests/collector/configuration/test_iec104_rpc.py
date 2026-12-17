"""Collector 的授权总召通过回环 gRPC、正式 Worker 和 IEC104 软件从站。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import grpc
import pytest

from collector.application.acquisition import DevicePlan, DeviceWorker
from collector.infrastructure.adapters.inbound.grpc.service import CollectorRpcService
from contracts import collector_pb2 as pb
from contracts import collector_pb2_grpc as rpc
from core.domain import ConnectionEndpoint, Device, DeviceId, Point, PointAccess, PointTable
from core.domain.identities import BusinessPointId, PointTableId
from core.domain.value_objects import Protocol
from core.infrastructure.protocol.iec104 import IEC104Driver
from core.infrastructure.rpc_auth import ScopedBearerInterceptor, method_scopes
from tests.fixtures.servers.iec104_server import IEC104MockServer
from tests.support.process import free_port
from tests.support.units import NONE_UNIT

pytestmark = [pytest.mark.module, pytest.mark.real_service, pytest.mark.iec104]


@pytest.mark.asyncio
async def test_authorized_interrogation_returns_exact_station_samples() -> None:
    station = IEC104MockServer(port=free_port(), data_points={100: 1500.5, 200: 50.0})
    endpoint = ConnectionEndpoint(host="127.0.0.1", port=station.port)
    device = Device(
        device_id=DeviceId("device_farm-a_1"),
        device_model_id="model_component_v1",
        endpoint=endpoint,
        device_group_ids=("group_farm-a",),
    )
    table = PointTable(
        point_table_id=PointTableId("iec_test"),
        protocol=Protocol(name="iec104"),
        points={
            name: Point(
                point_id=name,
                business_point_id=BusinessPointId(name),
                source_unit=NONE_UNIT,
                access=PointAccess.READ,
                ext={"ca": 1, "ioa": address, "type_id": "M_ME_NC_1"},
            )
            for name, address in (("power", 100), ("frequency", 200))
        },
    )
    driver = IEC104Driver(endpoint, table, {"interrogation_timeout": 5.0})
    plan = DevicePlan(
        device=device,
        point_table=table,
        interval=1.0,
        desired_state="START",
        mode="poll",
        device_type="turbine",
        point_table_id="iec_test",
        task_id="task-1",
        device_config_id="config-1",
    )
    # 此 RPC 不允许调用发布、配置变更或周期采集接口。
    unused: Any = object()
    worker = DeviceWorker(plan, driver, unused, timeout=7, connect_timeout=5, watchdog_interval=1)
    runtime: Any = SimpleNamespace(workers={(str(device.device_id), plan.task_id): worker})
    query, control = "q" * 40, "c" * 40
    service = pb.DESCRIPTOR.services_by_name["CollectorService"]
    guard = ScopedBearerInterceptor(
        {query: frozenset({"query"}), control: frozenset({"control"})},
        method_scopes(service.full_name, set(), {"InterrogateDevice"}),
    )
    server = grpc.aio.server(interceptors=[guard])
    rpc.add_CollectorServiceServicer_to_server(CollectorRpcService(unused, runtime, unused), server)
    port = server.add_insecure_port("127.0.0.1:0")
    await station.start()
    try:
        await driver.connect()
        await server.start()
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            stub = rpc.CollectorServiceStub(channel)
            request = pb.InterrogateDeviceRequest(device_id=str(device.device_id), common_address=1)
            with pytest.raises(grpc.aio.AioRpcError) as denied:
                await stub.InterrogateDevice(
                    request, metadata=(("authorization", f"Bearer {query}"),), timeout=5
                )
            assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
            reply = await stub.InterrogateDevice(
                request, metadata=(("authorization", f"Bearer {control}"),), timeout=10
            )
            assert reply.status == "SUCCESS"
            assert not reply.missing_point_ids and not reply.error_code
            assert [sample.point_id for sample in reply.samples] == ["frequency", "power"]
            assert [sample.value.double_value for sample in reply.samples] == [50.0, 1500.5]
            for sample in reply.samples:
                assert sample.quality.lower() == "good" and sample.freshness == "LIVE"
                assert sample.HasField("sample_timestamp") and sample.HasField("queried_at")
            assert not worker.last_samples
    finally:
        await server.stop(0)
        await driver.close()
        await station.stop()
