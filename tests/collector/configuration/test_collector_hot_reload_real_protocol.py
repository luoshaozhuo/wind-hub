"""UC-02-S03 real-protocol evidence: a PointTable change applies without restart.

The frozen Collector design (UC-02-S03) requires a PointTable change to come
back as APPLIED from a safe Reload, with a single atomic commit and no mixed
sample identity. These cases drive the real CollectorAcquisition.switch_task_state
path against a real Modbus TCP peer so the acceptance claim rests on an actual
protocol session, not a stub.
"""

from __future__ import annotations

import asyncio
import struct
from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import datetime
from types import SimpleNamespace
from typing import Any, cast

import grpc
import nats
import pytest

from collector.application.acquisition import (
    AcquisitionPlan,
    CollectorAcquisition,
    DevicePlan,
)
from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.inbound.grpc.service import (
    CollectorCommonService,
    CollectorRpcService,
)
from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from collector.infrastructure.runtime_config import collector_plan
from contracts import acquisition_frame as frame
from contracts import collector_pb2 as col
from contracts import collector_pb2_grpc, common_pb2_grpc
from contracts import common_pb2 as common
from contracts import configuration_pb2 as pb
from core.application import ConnectionHealth, ProtocolPort, WatchdogUseCase
from core.application.sample_columns import SampleBatchInput, SampleColumns
from core.configuration.semantic_identity import device_config_identity, point_table_identity
from core.domain import ConnectionEndpoint, Device, DeviceId, Point, PointAccess, PointTable
from core.domain.identities import BusinessPointId, PointTableId
from core.domain.value_objects import Protocol
from core.infrastructure.protocol.modbus.driver import ModbusDriver
from core.infrastructure.rpc_auth import ScopedBearerInterceptor, method_scopes
from tests.fixtures.servers.modbus_server import ModbusMockServer
from tests.support.process import free_port
from tests.support.units import NONE_UNIT

pytestmark = [pytest.mark.module, pytest.mark.real_service, pytest.mark.modbus]


@pytest.fixture
async def modbus_server() -> AsyncIterator[ModbusMockServer]:
    server = ModbusMockServer(port=free_port())
    await server.start()
    try:
        yield server
    finally:
        await server.stop()


def _point(point_id: str, address: int) -> Point:
    return Point(
        point_id=point_id,
        business_point_id=BusinessPointId(point_id),
        source_unit=NONE_UNIT,
        access=PointAccess.READ,
        ext={
            "address": address,
            "register_type": "holding",
            "data_type": "float32",
            "slave_id": 1,
        },
    )


def _table(*points: Point, table_id: str) -> PointTable:
    return PointTable(
        PointTableId(table_id),
        Protocol("modbus"),
        {point.point_id: point for point in points},
    )


class RecordingPublisher:
    def __init__(self) -> None:
        self.samples: dict[str, SampleBatchInput] = {}
        self.batches: list[tuple[str, str]] = []

    def update_site(self, site_id: str) -> None:
        self.site_id = site_id

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def publish(
        self,
        device_id: str,
        samples: SampleBatchInput,
        *,
        device_type: str,
        point_table_id: str,
        task_id: str,
        device_config_id: str,
        sample_time: datetime,
        expected_point_ids: tuple[str, ...],
    ) -> None:
        self.samples[point_table_id] = deepcopy(samples)
        self.batches.append((point_table_id, str(device_id)))


async def _wait_until(predicate: object, *, timeout: float = 5.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not predicate():  # type: ignore[operator]
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError("condition not met before deadline")
        await asyncio.sleep(0.02)


@pytest.mark.asyncio
async def test_point_table_change_is_applied_against_a_real_modbus_peer(
    modbus_server: ModbusMockServer,
) -> None:
    """A real protocol session is rebuilt and publishes under the new identity."""
    old_table = _table(_point("speed", 100), _point("power", 102), table_id="pt_old_table")
    new_table = _table(_point("speed", 100), table_id="pt_new_table")
    device = Device(
        device_id=DeviceId("device_farm-a_1"),
        device_model_id="model_component",
        endpoint=ConnectionEndpoint(host="127.0.0.1", port=modbus_server.port),
        device_group_ids=("group_farm-a",),
    )
    drivers: list[ModbusDriver] = []

    def factory(candidate: Device, table: PointTable) -> ProtocolPort:
        driver = ModbusDriver(
            candidate.endpoint,
            table,
            {"word_order": "big_endian", "timeout": 2.0},
        )
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    publisher = RecordingPublisher()
    runtime = CollectorAcquisition(factory, cast(Any, publisher))

    def _plan(table: PointTable) -> AcquisitionPlan:
        return AcquisitionPlan(
            "site",
            (
                DevicePlan(
                    device,
                    table,
                    0.05,
                    "START",
                    "poll",
                    device_type="device_type_component",
                    point_table_id=table.point_table_id,
                    task_id="task-component",
                    device_config_id="device_farm-a.0.0",
                ),
            ),
            2.0,
            2.0,
            0.05,
        )

    await runtime.start(_plan(old_table), revision="r1")
    try:
        key = (str(device.device_id), "task-component")
        await _wait_until(lambda: bool(publisher.batches))
        assert publisher.batches[-1][0] == "pt_old_table"
        first = drivers[0]

        # UC-02-S03: a PointTable change must come back APPLIED.
        await runtime.switch_task_state(_plan(new_table), revision="r2")

        assert runtime.workers[key].plan.point_table_id == "pt_new_table"
        assert len(drivers) == 2
        assert not first.is_open()
        await _wait_until(
            lambda: any(identity == "pt_new_table" for identity, _ in publisher.batches)
        )
        assert all(identity == str(device.device_id) for _, identity in publisher.batches)
        words = await modbus_server.read_holding(1, 100, 4)
        for table_id, ids in (
            ("pt_old_table", ("speed", "power")),
            ("pt_new_table", ("speed",)),
        ):
            samples = publisher.samples[table_id]
            assert isinstance(samples, SampleColumns) and samples.ids == ids
            for index, name in enumerate(ids):
                payload = struct.pack(">HH", *words[index * 2 : index * 2 + 2])
                pos = samples.positions[name]
                block = samples.raw[pos]
                start = samples.starts[pos]
                assert block is not None and block[start : start + samples.sizes[pos]] == payload
                assert samples.values[pos] == pytest.approx(struct.unpack(">f", payload)[0])
                assert samples.qualities[pos] == "good"
                assert (
                    samples.source[pos] is not None and samples.source[pos] == samples.received[pos]
                )
                assert not samples.device_clock[pos]
        assert modbus_server.write_count == 0
        # Every batch is bound to exactly one point table identity.
        assert {identity for identity, _ in publisher.batches} == {
            "pt_old_table",
            "pt_new_table",
        }
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_unchanged_plan_keeps_the_live_real_session(
    modbus_server: ModbusMockServer,
) -> None:
    """An APPLIED reload of an identical plan must not rebuild the protocol session."""
    table = _table(_point("speed", 100), table_id="pt_stable")
    device = Device(
        device_id=DeviceId("device_farm-a_1"),
        device_model_id="model_component",
        endpoint=ConnectionEndpoint(host="127.0.0.1", port=modbus_server.port),
        device_group_ids=("group_farm-a",),
    )
    drivers: list[ModbusDriver] = []

    def factory(candidate: Device, candidate_table: PointTable) -> ProtocolPort:
        driver = ModbusDriver(
            candidate.endpoint,
            candidate_table,
            {"word_order": "big_endian", "timeout": 2.0},
        )
        drivers.append(driver)
        return cast(ProtocolPort, driver)

    publisher = RecordingPublisher()
    runtime = CollectorAcquisition(factory, cast(Any, publisher))
    plan = AcquisitionPlan(
        "site",
        (
            DevicePlan(
                device,
                table,
                0.05,
                "START",
                "poll",
                device_type="device_type_component",
                point_table_id=table.point_table_id,
                task_id="task-component",
                device_config_id="device_farm-a.0.0",
            ),
        ),
        2.0,
        2.0,
        0.05,
    )
    await runtime.start(plan, revision="r1")
    try:
        key = (str(device.device_id), "task-component")
        await _wait_until(lambda: bool(publisher.batches))
        original = runtime.workers[key]

        await runtime.switch_task_state(plan, revision="r2")

        assert runtime.workers[key] is original
        assert len(drivers) == 1
        await _wait_until(lambda: len(publisher.batches) >= 2)
    finally:
        await runtime.stop()


@pytest.mark.asyncio
async def test_watchdog_reconnect_preserves_modbus_read_plan(
    modbus_server: ModbusMockServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = _table(_point("speed", 100), table_id="pt_watchdog")
    driver = ModbusDriver(ConnectionEndpoint("127.0.0.1", modbus_server.port), table, {})

    async def health() -> ConnectionHealth:
        return ConnectionHealth(healthy=driver.is_open())

    async def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("重连不得重装点表")

    monkeypatch.setattr(ModbusDriver, "update_point_table", forbidden)
    watchdog = WatchdogUseCase(
        health=health,
        close=driver.close,
        connect=driver.connect,
        interval=1,
        health_timeout=2,
        connect_timeout=5,
    )
    await driver.connect()
    try:
        keys = ("speed",)
        original = await driver.read_many(keys)
        plan = driver._read_plan_cache[keys]
        previous = driver._session
        generation = driver._active_version
        await watchdog.reconnect()
        assert driver.is_open() and driver._session is not previous
        assert driver._read_plan_cache[keys] is plan
        assert driver._active_version == generation
        assert driver._point_table is table
        assert (await driver.read_many(keys))[0].value == original[0].value
    finally:
        await driver.close()


def _wire_plan(port: int):
    response = pb.ServiceRuntimeConfigResponse(service_type=pb.SERVICE_COLLECTOR)
    config = response.collector
    config.service.service_id = "collector-proof"
    config.service.farm_id = config.farm.farm_id = "farm-proof"
    config.service.enabled = config.farm.enabled = config.broker.enabled = True
    fields = config.service_parameters.fields
    fields.add(column="max_samples_per_batch").value.sint64_value = 500
    fields.add(column="max_batch_bytes").value.sint64_value = 1048576
    for column in (
        "connect_timeout_s",
        "read_timeout_s",
        "watchdog_interval_s",
        "health_timeout_s",
        "shutdown_timeout_s",
    ):
        fields.add(column=column).value.double_value = 3.0
    table = config.point_tables.add(table_name="pt_registers", protocol="modbus")
    for name, address in (("speed", 100), ("power", 102)):
        point = table.points.add(
            point_name=name,
            point_groups=["acquisition"],
            business_point_name=name,
            protocol="modbus",
            raw_dtype="float32",
            dtype="float32",
            raw_unit="none",
            raw_quantity="dimensionless",
            raw_scale_to_base=1.0,
            scale=1.0,
        )
        mapping = point.protocol_address_fields
        mapping.add(column="address").value.sint64_value = address
        mapping.add(column="register_type").value.string_value = "holding"
        mapping.add(column="slave_id").value.sint64_value = 1
    device = config.devices.add(
        device_id="device-proof",
        farm_id=config.farm.farm_id,
        group="group-proof",
        model_id="model_component",
        protocol=table.protocol,
        ip="127.0.0.1",
        port=port,
        enabled=True,
        device_type="turbine",
        point_table_name=table.table_name,
    )
    task = config.tasks.add(
        id="task-proof",
        collector_id=config.service.service_id,
        device_group=device.group,
        model_id=device.model_id,
        point_group="acquisition",
        interval_ms=60000,
        enabled=True,
        effective_enabled=True,
    )

    def factory(candidate: Device, selected: PointTable) -> ProtocolPort:
        driver = ModbusDriver(
            candidate.endpoint, selected, {"word_order": "big_endian", "timeout": 2.0}
        )
        return cast(ProtocolPort, driver)

    return response, config, table, device, task, factory


@pytest.mark.docker
@pytest.mark.asyncio
async def test_real_modbus_registers_match_nats_sample_batch(
    modbus_server: ModbusMockServer, nats_service: str
) -> None:
    """从正式 DTO 构建采集计划，经独立 NATS 订阅核对同一轮源数据。"""
    response, config, table, device, task, factory = _wire_plan(modbus_server.port)
    publisher = CollectorPublisher(
        servers=[nats_service],
        site_id=config.farm.farm_id,
        collector_id=config.service.service_id,
        delivery="realtime",
    )
    runtime = CollectorAcquisition(factory, publisher)
    client = await nats.connect(servers=[nats_service])
    try:
        subject = "wh.hist.batch.task-proof.device-proof"
        subscription = await client.subscribe(subject.replace("wh.hist.", "wh.live."))
        await client.flush()
        await runtime.start(collector_plan(response), revision="r1")
        try:
            message = await subscription.next_msg(timeout=10)
            batch = frame.decode(
                subject,
                message.data,
                frame.Layout(
                    "turbine",
                    device_config_identity(device, table),
                    point_table_identity(table),
                    ("power", "speed"),
                    farm="farm-proof",
                    collector="collector-proof",
                ),
                mode="realtime",
                max_samples=500,
                max_bytes=1048576,
            )
            assert batch.point_table_id == point_table_identity(table)
            assert batch.device_config_id == device_config_identity(device, table)
            assert batch.task_id == task.id and batch.device_id == device.device_id
            assert [item.point_id for item in batch.samples] == ["power", "speed"]
            words = await modbus_server.read_holding(1, 100, 4)
            for index, sample in enumerate(reversed(batch.samples)):
                payload = struct.pack(">HH", *words[2 * index : 2 * index + 2])
                assert sample.raw_payload_hex == payload.hex()
                assert sample.value == pytest.approx(struct.unpack(">f", payload)[0])
                assert sample.quality == "good" and sample.sample_time == batch.sample_time
                assert sample.source_time is not None and sample.source_time == sample.receive_time
            await _verify_collector_rpc(response, runtime, publisher)
            assert modbus_server.write_count == 0
        finally:
            await runtime.stop()
    finally:
        await client.close()


async def _verify_collector_rpc(
    response: pb.ServiceRuntimeConfigResponse,
    runtime: CollectorAcquisition,
    publisher: CollectorPublisher,
) -> None:
    """复用真实采集会话，隔离只读诊断与任务控制，禁止诊断触发额外发布。"""
    service = col.DESCRIPTOR.services_by_name["CollectorService"]
    controls = {"StopTask", "StartTask", "InterrogateDevice"}
    queries = {method.name for method in service.methods} - controls
    query_token, control_token = "q" * 40, "c" * 40
    guard = ScopedBearerInterceptor(
        {query_token: frozenset({"query"}), control_token: frozenset({"control"})},
        method_scopes(service.full_name, queries, controls),
    )
    server = grpc.aio.server(interceptors=[guard])
    manager: Any = SimpleNamespace(current=SimpleNamespace(source=SimpleNamespace(config=response)))
    collector_pb2_grpc.add_CollectorServiceServicer_to_server(
        CollectorRpcService(manager, runtime, publisher), server
    )
    common_pb2_grpc.add_CommonServiceServicer_to_server(
        CollectorCommonService(
            response.collector.service.service_id, manager, runtime, publisher, CollectorTelemetry()
        ),
        server,
    )
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            stub = collector_pb2_grpc.CollectorServiceStub(channel)
            query: dict[str, Any] = {
                "metadata": (("authorization", f"Bearer {query_token}"),),
                "timeout": 5,
            }
            control: dict[str, Any] = {
                "metadata": (("authorization", f"Bearer {control_token}"),),
                "timeout": 5,
            }
            device = response.collector.devices[0].device_id
            task = response.collector.tasks[0].id
            devices = await stub.ListDevices(col.ListDevicesRequest(), **query)
            detail = await stub.GetDevice(col.DeviceQuery(device_id=device), **query)
            assert [item.device_id for item in devices.devices] == [device]
            assert detail.device.task_id == task and detail.device.protocol == "modbus"
            points = await stub.ListPoints(col.ListPointsRequest(device_id=device), **query)
            assert {item.point_id for item in points.points} == {"power", "speed"}
            for item in points.points:
                point = await stub.GetPoint(
                    col.PointQuery(device_id=device, point_id=item.point_id), **query
                )
                assert point.point == item and item.readable and not item.writable
            values = await stub.ReadPoints(
                col.ReadPointsRequest(device_id=device, point_ids=["speed", "power"]), **query
            )
            assert [item.point_id for item in values.samples] == ["speed", "power"]
            assert all(item.HasField("value") for item in values.samples)
            tasks = await stub.ListTasks(col.ListTasksRequest(), **query)
            original = (await stub.GetTask(common.ObjectId(id=task), **query)).task
            assert original.desired_state == "START"
            assert tasks.tasks[0].revision == original.revision
            await _wait_until(lambda: publisher.published >= 1)
            status = await stub.GetPublishingStatus(col.GetPublishingStatusRequest(), **query)
            assert status.channels[0].nats_connected and status.channels[0].published == 1
            before = publisher.attempted
            diagnostics = common_pb2_grpc.CommonServiceStub(channel)
            selected = ["DEVICE_HEALTH", "POINT_READ", "ENCODING"]
            partial = await diagnostics.Diagnose(
                common.DiagnoseRequest(target_id=device, stages=selected), **query
            )
            assert partial.overall_status == "PASS" and not partial.limitations, str(partial)
            expected = [(name, "PASS") for name in selected]
            assert [(stage.stage, stage.status) for stage in partial.stages] == expected
            diag = await diagnostics.Diagnose(common.DiagnoseRequest(target_id=device), **query)
            assert [(stage.stage, stage.status) for stage in diag.stages] == [
                *expected,
                ("NATS_CONNECTION", "PASS"),
                ("NATS_PUBLISH", "NOT_RUN"),
            ]
            assert diag.overall_status == "UNKNOWN"
            assert all(
                stage.source == "collector" and stage.HasField("observed_at")
                for stage in diag.stages
            )
            assert list(diag.limitations) == [
                "NATS_PUBLISH: no authorized isolated diagnostic Subject is configured"
            ]
            assert publisher.attempted == before
            with pytest.raises(grpc.aio.AioRpcError) as wrong_protocol:
                await stub.InterrogateDevice(
                    col.InterrogateDeviceRequest(device_id=device), **control
                )
            assert wrong_protocol.value.code() == grpc.StatusCode.INVALID_ARGUMENT
            stop = common.OperationRequest(id=task, expected_revision=original.revision)
            with pytest.raises(grpc.aio.AioRpcError) as denied:
                await stub.StopTask(stop, **query)
            assert denied.value.code() == grpc.StatusCode.PERMISSION_DENIED
            assert runtime.task_revision(task) == original.revision
            stopped = await stub.StopTask(stop, **control)
            assert stopped.accepted and runtime.task_intent(task) == "STOP"
            with pytest.raises(grpc.aio.AioRpcError) as stale:
                await stub.StartTask(stop, **control)
            assert stale.value.code() == grpc.StatusCode.ABORTED
            assert runtime.task_intent(task) == "STOP"
            started = await stub.StartTask(
                common.OperationRequest(id=task, expected_revision=stopped.revision), **control
            )
            assert started.accepted and runtime.task_intent(task) == "START"
            assert runtime.task_revision(task) == started.revision != stopped.revision
    finally:
        await server.stop(0)


def _collector_process(port, url, pipe, *, reading=False):
    import signal

    async def run():
        stopped = asyncio.Event()
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stopped.set)
        response, config, _, _, _, factory = _wire_plan(port)

        class PausedPublisher(CollectorPublisher):
            async def _send_live(self, batch):
                pipe.send(batch.batch_id)
                await asyncio.wait_for(stopped.wait(), 10)
                await super()._send_live(batch)

        publisher = PausedPublisher(
            servers=[url],
            site_id=config.farm.farm_id,
            collector_id=config.service.service_id,
            delivery="realtime",
        )
        runtime = CollectorAcquisition(factory, publisher)
        await runtime.start(collector_plan(response), revision="r1")
        try:
            await asyncio.wait_for(stopped.wait(), 15)
            if reading:
                pipe.send("stopping")
        finally:
            await runtime.stop()
        assert not runtime._workers and not runtime._stopping
        assert publisher._connection is None and publisher._task is None
        pipe.send((publisher.published, publisher.published_samples, publisher.dropped))

    asyncio.run(run())


@pytest.mark.docker
async def test_sigterm_drains_admitted_modbus_cycle(modbus_server, nats_service):
    import multiprocessing

    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    args = (modbus_server.port, nats_service, child)
    proc = context.Process(target=_collector_process, args=args)
    client = await nats.connect(servers=[nats_service])
    subject = "wh.hist.batch.task-proof.device-proof"
    try:
        subscription = await client.subscribe(subject.replace("wh.hist.", "wh.live."))
        await client.flush()
        proc.start()
        child.close()
        assert await asyncio.to_thread(parent.poll, 20)
        batch_id = parent.recv()
        assert subscription.pending_msgs == 0
        proc.terminate()
        msg = await subscription.next_msg(timeout=8)
        _, _, table, device, _, _ = _wire_plan(modbus_server.port)
        batch = frame.decode(
            subject,
            msg.data,
            frame.Layout(
                "turbine",
                device_config_identity(device, table),
                point_table_identity(table),
                ("power", "speed"),
                farm="farm-proof",
                collector="collector-proof",
            ),
            mode="realtime",
            max_samples=500,
            max_bytes=1048576,
        )
        assert batch.batch_id == batch_id
        assert [item.point_id for item in batch.samples] == ["power", "speed"]
        assert await asyncio.to_thread(parent.poll, 10)
        assert parent.recv() == (1, 2, 0)
        await asyncio.to_thread(proc.join, 10)
        assert proc.exitcode == 0
        await client.flush()
        assert subscription.pending_msgs == 0 and modbus_server.write_count == 0
    finally:
        if proc.is_alive():
            proc.kill()
            await asyncio.to_thread(proc.join, 5)
        parent.close()
        child.close()
        await client.close()


@pytest.mark.docker
async def test_sigterm_with_unanswered_native_read(modbus_server, nats_service):
    import multiprocessing

    reached = asyncio.Event()
    release = asyncio.Event()
    completed = asyncio.get_running_loop().create_future()

    async def relay(reader, writer):
        upstream = None
        try:
            peer, upstream = await asyncio.open_connection("127.0.0.1", modbus_server.port)
            request = await reader.readexactly(12)
            assert request[7] == 3
            upstream.write(request)
            await upstream.drain()
            header = await peer.readexactly(6)
            response = header + await peer.readexactly(int.from_bytes(header[4:6], "big"))
            reached.set()
            await release.wait()
            writer.write(response)
            await writer.drain()
            assert await reader.read(1) == b""
            completed.set_result(True)
        except Exception as exc:
            if not completed.done():
                completed.set_exception(exc)
        finally:
            if upstream is not None:
                upstream.close()
            writer.close()

    listener = await asyncio.start_server(relay, "127.0.0.1", 0)
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    process = context.Process(
        target=_collector_process,
        args=(listener.sockets[0].getsockname()[1], nats_service, child),
        kwargs={"reading": True},
    )
    try:
        process.start()
        child.close()
        await asyncio.wait_for(reached.wait(), 15)
        process.terminate()
        assert await asyncio.to_thread(parent.poll, 2) and parent.recv() == "stopping"
        assert process.is_alive()
        release.set()
        assert await asyncio.wait_for(completed, 5)
        assert await asyncio.to_thread(parent.poll, 5)
        assert parent.recv() == (0, 0, 0)
        await asyncio.to_thread(process.join, 8)
        assert process.exitcode == 0 and modbus_server.write_count == 0
    finally:
        release.set()
        listener.close()
        await listener.wait_closed()
        if process.is_alive():
            process.kill()
            await asyncio.to_thread(process.join, 5)
        parent.close()
        child.close()
