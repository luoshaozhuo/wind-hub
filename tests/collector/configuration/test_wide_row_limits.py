"""Collector F4：Reliable 宽行计划期可行性校验（编码字节下限 + 全部设备）。

设计 Collector_软件设计_v2_27 §8.3.1 要求「超限不得拆分一个历史同步采样事件后仍冒充
完整设备宽表行；应报告配置不可满足或明确拒绝该计划」。这些用例独立验证：START 与
STOP 计划都受约束、`max_samples_per_batch` 与 `max_batch_bytes` 两界都生效、非法宽行
被拒、有效边界放行，以及运行期实际载荷超过静态最小值时仍被完整拒绝且不持久受理。
"""

from __future__ import annotations

import pytest

from collector.application.batch_builder import BatchBuilder
from collector.infrastructure.runtime_config import collector_plan
from contracts import configuration_pb2 as config_pb

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _reliable_config(
    *,
    points: int,
    max_samples: int = 500,
    max_bytes: int = 1_048_576,
    task_enabled: bool = True,
    device_enabled: bool = True,
) -> config_pb.ServiceRuntimeConfigResponse:
    response = config_pb.ServiceRuntimeConfigResponse(
        service_type=config_pb.SERVICE_COLLECTOR,
        service_id="collector-reliable",
        config_hash="a" * 64,
    )
    dto = response.collector
    dto.service.service_id = "collector-reliable"
    dto.service.hostname = "collector"
    dto.service.bind_host = "0.0.0.0"
    dto.service.port = 50051
    dto.service.enabled = True
    dto.service.farm_id = "farm-a"
    dto.farm.farm_id = "farm-a"
    dto.farm.enabled = True

    broker = dto.broker
    broker.id = "broker-1"
    broker.hostname = "nats"
    broker.port = 4222
    broker.enabled = True

    parameters = {
        "delivery_mode": "reliable",
        "read_timeout_s": 5.0,
        "connect_timeout_s": 10.0,
        "watchdog_interval_s": 5.0,
        "shutdown_timeout_s": 30.0,
        "health_timeout_s": 1.0,
        "max_samples_per_batch": max_samples,
        "max_batch_bytes": max_bytes,
        "queue_capacity": 64,
        "enqueue_timeout_s": 2.0,
    }
    for column, value in parameters.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        if isinstance(value, bool):
            entry.value.bool_value = value
        elif isinstance(value, int):
            entry.value.sint64_value = value
        elif isinstance(value, float):
            entry.value.double_value = value
        else:
            entry.value.string_value = str(value)

    task = dto.tasks.add()
    task.id = "task-a"
    task.collector_id = "collector-reliable"
    task.device_group = "group-a"
    task.point_group = "all"
    task.interval_ms = 1000
    task.enabled = task_enabled
    task.effective_enabled = task_enabled

    device = dto.devices.add()
    device.device_id = "device-1"
    device.farm_id = "farm-a"
    device.group = "group-a"
    device.model_id = "model-1"
    device.protocol = "modbus"
    device.device_type = "wind_turbine"
    device.point_table_name = "pt-wide"
    device.ip = "127.0.0.1"
    device.port = 1502
    device.enabled = device_enabled

    table = dto.point_tables.add()
    table.table_name = "pt-wide"
    table.protocol = "modbus"
    for index in range(points):
        point = table.points.add()
        point.point_name = f"p{index}"
        point.business_point_name = f"bp{index}"
        point.dtype = "float64"
        point.raw_unit = "rpm"
        point.raw_quantity = "angular_velocity"
        point.raw_scale_to_base = 1.0
        point.scale = 1.0
    return response


def test_valid_boundary_plan_is_accepted() -> None:
    """有效边界：恰好填满 sample 与 byte 上限的宽行计划必须放行。"""
    plan = collector_plan(_reliable_config(points=3, max_samples=3, max_bytes=1_048_576))
    assert len(plan.devices) == 1
    assert plan.devices[0].desired_state == "START"


def test_start_plan_exceeding_max_samples_is_rejected() -> None:
    with pytest.raises(ValueError, match="cannot fit|max_samples"):
        collector_plan(_reliable_config(points=5, max_samples=3))


def test_stop_plan_exceeding_max_samples_is_rejected() -> None:
    """STOP 计划同样受约束：后续 StartTask 不得激活不可能的宽行计划。"""
    with pytest.raises(ValueError, match="cannot fit|max_samples"):
        collector_plan(
            _reliable_config(points=5, max_samples=3, task_enabled=False, device_enabled=False)
        )


def test_start_plan_exceeding_max_bytes_is_rejected() -> None:
    """字节界也必须在计划期拦截，不能只看条数。"""
    with pytest.raises(ValueError, match="cannot fit"):
        collector_plan(_reliable_config(points=3, max_samples=100, max_bytes=120))


def test_stop_plan_exceeding_max_bytes_is_rejected() -> None:
    with pytest.raises(ValueError, match="cannot fit"):
        collector_plan(
            _reliable_config(
                points=3,
                max_samples=100,
                max_bytes=120,
                task_enabled=False,
                device_enabled=False,
            )
        )


def test_partial_point_group_wide_row_is_rejected() -> None:
    """非法宽行：点组过滤后不再是完整物理点表时必须拒绝。"""
    response = _reliable_config(points=4, max_samples=500)
    response.collector.tasks[0].point_group = "subset"
    for point in response.collector.point_tables[0].points:
        point.point_groups.append("subset" if point.point_name == "p0" else "other")
    with pytest.raises(ValueError, match="complete physical PointTable"):
        collector_plan(response)


def test_runtime_payload_above_the_static_floor_is_wholly_rejected_and_not_persisted() -> None:
    """运行期实际载荷超过静态最小值时，仍须完整拒绝且不持久受理。

    计划期用全 NOT_COLLECTED 行建立字节下限；真实值载荷更大。发布侧的
    all-or-nothing 守卫必须整事件拒绝，不得拆分、不得持久化部分批次。
    """
    # 计划期：3 点全 not_collected 的下限可通过。
    plan = collector_plan(_reliable_config(points=3, max_samples=100, max_bytes=100_000))
    assert len(plan.devices) == 1

    # 运行期：同样 3 点但带大体积原始载荷，编码后超过 max_bytes。
    builder = BatchBuilder(
        site_id="farm-a",
        collector_id="collector-reliable",
        delivery="reliable",
        max_staleness_ms=500,
        max_samples_per_batch=100,
        max_batch_bytes=400,
    )
    from datetime import UTC, datetime

    from core.application import ProtocolSample

    samples = tuple(
        ProtocolSample(point_id=f"p{index}", value=1.0, timestamp=datetime.now(UTC))
        for index in range(3)
    )
    with pytest.raises(ValueError):
        builder.pack(
            "device-1",
            samples,
            device_type="wind_turbine",
            point_table_id="pt_" + "b" * 64,
            task_id="task-a",
            device_config_id="dev_" + "c" * 64,
            sample_time=datetime.now(UTC),
            expected_point_ids=("p0", "p1", "p2"),
        )


@pytest.mark.parametrize("enabled", [True, False])
def test_iec104_reliable_uses_synchronized_plan_instead_of_listen(enabled: bool) -> None:
    response = _reliable_config(points=2, task_enabled=enabled)
    response.collector.devices[0].protocol = "iec104"
    response.collector.point_tables[0].protocol = "iec104"
    plan = collector_plan(response)
    assert len(plan.devices) == 1
    assert plan.devices[0].mode == "poll"
    assert plan.devices[0].desired_state == ("START" if enabled else "STOP")


def test_iec104_realtime_keeps_native_listen() -> None:
    response = _reliable_config(points=2)
    response.collector.devices[0].protocol = "iec104"
    response.collector.point_tables[0].protocol = "iec104"
    for field in response.collector.service_parameters.fields:
        if field.column == "delivery_mode":
            field.value.string_value = "realtime"
    plan = collector_plan(response)
    assert plan.devices[0].mode == "listen"



def _iec104_mixed_monitoring_and_controls() -> config_pb.ServiceRuntimeConfigResponse:
    response = _reliable_config(points=3)
    response.collector.devices[0].protocol = "iec104"
    table = response.collector.point_tables[0]
    table.protocol = "iec104"
    for index, (entry, kind) in enumerate(
        zip(table.points, ("M_ME_NC_1", "M_ME_NC_1", "C_SE_NC_1"), strict=True)
    ):
        for column, value in (("ca", 1), ("ioa", 100 + index), ("type", kind)):
            field = entry.protocol_address_fields.add()
            field.column = column
            if isinstance(value, int):
                field.value.sint64_value = value
            else:
                field.value.string_value = value
    return response


def test_iec104_mixed_control_table_collects_only_complete_monitoring_set() -> None:
    response = _iec104_mixed_monitoring_and_controls()
    plan = collector_plan(response)
    assert len(plan.devices) == 1
    assert plan.devices[0].mode == "poll"
    assert tuple(plan.devices[0].point_table.points) == ("p0", "p1")
    assert set(plan.devices[0].data_types) == {"p0", "p1"}
    assert "p2" not in plan.devices[0].point_table.points


def test_iec104_mixed_table_rejects_missing_monitoring_point_group() -> None:
    response = _iec104_mixed_monitoring_and_controls()
    task = response.collector.tasks[0]
    task.point_group = "subset"
    response.collector.point_tables[0].points[0].point_groups.append("subset")
    with pytest.raises(ValueError, match="complete readable PointTable"):
        collector_plan(response)


def test_iec104_mixed_table_realtime_excludes_control_points_too() -> None:
    response = _iec104_mixed_monitoring_and_controls()
    for field in response.collector.service_parameters.fields:
        if field.column == "delivery_mode":
            field.value.string_value = "realtime"
    plan = collector_plan(response)
    assert plan.devices[0].mode == "listen"
    assert tuple(plan.devices[0].point_table.points) == ("p0", "p1")
