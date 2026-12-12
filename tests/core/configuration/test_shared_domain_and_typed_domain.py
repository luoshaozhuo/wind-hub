"""CORE-TC-01 共享领域与类型化 DTO 直接验收（冻结设计 §5.2/§5.3/§5.4）。

锚定本轮整改：局部 RuntimePoint DTO 缺基准单位不拒绝、冲突基准拒绝、
协议白名单、单位元数据冲突拒绝。
"""

from __future__ import annotations

import math

import pytest

from contracts import configuration_pb2 as pb
from core.configuration.typed_domain import _writable, build_runtime_domain
from core.domain.unit import Quantity, Unit, UnitCatalog

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _point(
    name: str,
    *,
    business: str = "bp-power",
    protocol: str = "modbus",
    dtype: str = "float32",
    raw_unit: str = "raw",
    business_unit: str = "kw",
    raw_quantity: str = "active_power",
    business_quantity: str = "active_power",
    raw_scale: float = 1.0,
    business_scale: float = 1000.0,
) -> pb.RuntimePoint:
    point = pb.RuntimePoint()
    point.point_name = name
    point.point_set_id = "set-1"
    point.business_point_name = business
    point.protocol = protocol
    point.raw_dtype = dtype
    point.dtype = dtype
    point.raw_unit = raw_unit
    point.business_unit = business_unit
    point.raw_unit_symbol = raw_unit
    point.business_unit_symbol = business_unit
    point.raw_quantity = raw_quantity
    point.business_quantity = business_quantity
    point.raw_scale_to_base = raw_scale
    point.raw_offset_to_base = 0.0
    point.business_scale_to_base = business_scale
    point.business_offset_to_base = 0.0
    point.scale = 1.0
    point.offset = 0.0
    return point


def _table(
    name: str = "table-1", points: tuple[pb.RuntimePoint, ...] | None = None
) -> pb.RuntimePointTable:
    table = pb.RuntimePointTable()
    table.table_name = name
    table.protocol = "modbus"
    for point in points or (_point("p1"),):
        table.points.append(point)
    return table


def _device(
    device_id: str = "dev-1",
    *,
    table: str = "table-1",
    model: str = "model-1",
    protocol: str = "modbus",
    enabled: bool = True,
) -> pb.RuntimeDevice:
    device = pb.RuntimeDevice()
    device.device_id = device_id
    device.farm_id = "farm-a"
    device.group = "g1"
    device.model_id = model
    device.protocol = protocol
    device.ip = "10.0.0.1"
    device.port = 502
    device.enabled = enabled
    device.device_type = "turbine"
    device.point_table_name = table
    return device


# ---------------------------------------------------------------------------
# §5.2 SharedDomainSnapshot 引用闭合与不变量
# ---------------------------------------------------------------------------


def test_runtime_domain_builds_reference_closure() -> None:
    snapshot = build_runtime_domain(
        farm_id="farm-a",
        revision="rev-1",
        devices_source=(_device(),),
        point_tables_source=(_table(),),
        enabled_ids=frozenset({"dev-1"}),
    )
    assert "dev-1" in snapshot.site.devices
    assert "model-1" in snapshot.device_models  # Device → Model → PointTable 闭包
    table = snapshot.point_tables["table-1"]
    assert table.point_for_business("bp-power") is not None
    assert table.protocol.name == "modbus"


def test_business_point_reusable_across_tables_and_devices() -> None:
    """跨点表/设备复用业务点合法；仅"单表内唯一"（§5.1-3）。"""
    snapshot = build_runtime_domain(
        farm_id="farm-a",
        revision="rev-1",
        devices_source=(
            _device("dev-1", table="table-1", model="model-1"),
            _device("dev-2", table="table-2", model="model-2"),
        ),
        point_tables_source=(
            _table("table-1", (_point("p1", business="bp-shared"),)),
            _table("table-2", (_point("p2", business="bp-shared"),)),
        ),
        enabled_ids=frozenset({"dev-1", "dev-2"}),
    )
    assert snapshot.point_tables["table-1"].point_for_business("bp-shared") is not None
    assert snapshot.point_tables["table-2"].point_for_business("bp-shared") is not None


def test_duplicate_point_table_and_point_rejected() -> None:
    with pytest.raises(ValueError, match="duplicate PointTable"):
        build_runtime_domain(
            farm_id="farm-a",
            revision="rev-1",
            devices_source=(_device(),),
            point_tables_source=(_table("table-1"), _table("table-1")),
            enabled_ids=frozenset({"dev-1"}),
        )
    with pytest.raises(ValueError, match="duplicate point identity"):
        build_runtime_domain(
            farm_id="farm-a",
            revision="rev-1",
            devices_source=(_device(),),
            point_tables_source=(_table(points=(_point("p1"), _point("p1"))),),
            enabled_ids=frozenset({"dev-1"}),
        )


def test_protocol_mismatch_and_unsupported_protocol_rejected() -> None:
    bad_protocol = _table()
    bad_protocol.protocol = "profibus"  # 本轮整改：白名单外协议拒绝
    with pytest.raises(ValueError, match="unsupported PointTable protocol"):
        build_runtime_domain(
            farm_id="farm-a",
            revision="rev-1",
            devices_source=(_device(),),
            point_tables_source=(bad_protocol,),
            enabled_ids=frozenset({"dev-1"}),
        )
    mismatch = _point("p1", protocol="ads")
    with pytest.raises(ValueError, match="differs from enclosing"):
        build_runtime_domain(
            farm_id="farm-a",
            revision="rev-1",
            devices_source=(_device(),),
            point_tables_source=(_table(points=(mismatch,)),),
            enabled_ids=frozenset({"dev-1"}),
        )


def test_conflicting_canonical_unit_metadata_rejected() -> None:
    """同一 unit_id 在不同点位携带冲突换算元数据必须拒绝。"""
    a = _point("p1", raw_unit="u1", raw_scale=1.0)
    b = _point("p2", business="bp2", raw_unit="u1", raw_scale=2.0)
    with pytest.raises(ValueError, match="conflicting canonical Unit metadata"):
        build_runtime_domain(
            farm_id="farm-a",
            revision="rev-1",
            devices_source=(_device(),),
            point_tables_source=(_table(points=(a, b)),),
            enabled_ids=frozenset({"dev-1"}),
        )


def test_partial_unit_mapping_without_base_units_is_accepted() -> None:
    """局部 RuntimePoint DTO 不保证携带全部基准单位——不得拒绝或凭空合成（§5.3）。"""
    snapshot = build_runtime_domain(
        farm_id="farm-a",
        revision="rev-1",
        devices_source=(_device(),),
        point_tables_source=(_table(),),
        enabled_ids=frozenset({"dev-1"}),
    )
    # 未提供完整基准闭合仍成功构造；不得虚构基准单位
    assert snapshot.point_tables["table-1"].point_for_business("bp-power") is not None


def test_enabled_device_must_belong_to_farm_closure() -> None:
    with pytest.raises(ValueError, match="enabled device ID"):
        build_runtime_domain(
            farm_id="farm-a",
            revision="rev-1",
            devices_source=(_device(),),
            point_tables_source=(_table(),),
            enabled_ids=frozenset({"dev-1", "ghost"}),
        )


# ---------------------------------------------------------------------------
# §5.3 UnitCatalog 严格闭合与非法换算
# ---------------------------------------------------------------------------


def test_unit_catalog_requires_valid_base_and_rejects_conflicts() -> None:
    q = Quantity("active_power")
    base = Unit(unit_id="watt", symbol="W", quantity=q)
    derived = Unit(unit_id="kilowatt", symbol="kW", quantity=q, scale_to_base=1000.0)
    catalog = UnitCatalog.build(quantities={"active_power": "watt"}, units=(base, derived))
    assert catalog.base_units["active_power"] == "watt"

    with pytest.raises(ValueError, match="duplicate unit ID"):
        UnitCatalog.build(
            quantities={"active_power": "watt"},
            units=(base, base),
        )
    with pytest.raises(ValueError, match="undefined quantity|not defined|missing or invalid"):
        UnitCatalog.build(quantities={"active_power": "ghost"}, units=(base,))
    non_identity = Unit(unit_id="odd", symbol="o", quantity=q, scale_to_base=2.0)
    with pytest.raises(ValueError, match="base Unit|transform|scale_to_base"):
        UnitCatalog.build(
            quantities={"active_power": "odd"}, units=(non_identity,)
        )  # 基准单位必须恒等变换


def test_unit_conversion_scale_offset_and_quantity_guard() -> None:
    from core.domain.unit import convert_value

    q = Quantity("active_power")
    kilowatt = Unit(
        unit_id="kilowatt", symbol="kW", quantity=q, scale_to_base=1000.0, offset_to_base=1.0
    )
    watt = Unit(unit_id="watt", symbol="W", quantity=q, scale_to_base=1.0, offset_to_base=0.0)
    # 真实走 convert_value 的 scale+offset 换算，而不是在测试内重算公式。
    assert convert_value(2.0, kilowatt, watt) == 2001.0
    assert convert_value(2001.0, watt, kilowatt) == 2.0
    # 跨 Quantity 拒绝（换算守卫本体）。
    kilovar = Unit(
        unit_id="kilovar",
        symbol="kvar",
        quantity=Quantity("reactive_power"),
        scale_to_base=1000.0,
    )
    with pytest.raises(ValueError):
        convert_value(1.0, kilowatt, kilovar)
    for bad in (math.nan, math.inf):
        with pytest.raises(ValueError):
            Unit(unit_id="x", symbol="x", quantity=q, scale_to_base=bad)  # 非有限换算参数拒绝
    with pytest.raises(ValueError):
        Unit(unit_id="y", symbol="y", quantity=q, scale_to_base=0.0)  # 零系数拒绝
    with pytest.raises(ValueError):
        Unit(unit_id="z", symbol="z", quantity=q, scale_to_base=-1.0)  # 负系数拒绝


@pytest.mark.parametrize(
    ("protocol", "address", "expected"),
    [
        ("ads", {"symbol": "MAIN.active_power_setpoint"}, True),
        ("ads", {"symbol": "  "}, False),
        ("ads", {"index_group": 16416, "index_offset": 8}, False),
        ("modbus", {"register_type": "holding"}, True),
        ("modbus", {"register_type": "input"}, False),
        ("iec104", {"type": "C_SE_NC_1"}, True),
        ("iec104", {"type": "M_ME_NC_1"}, False),
    ],
)
def test_protocol_writable_semantics_are_explicit(
    protocol: str, address: dict[str, object], expected: bool
) -> None:
    assert _writable(protocol, address) is expected


def test_ads_typed_snapshot_admits_symbol_write_without_weakening_other_protocols() -> None:
    point = _point(
        "active_power_setpoint",
        business="ads_power_setpoint",
        protocol="ads",
    )
    address = point.protocol_address_fields.add()
    address.column = "symbol"
    address.value.string_value = "MAIN.active_power_setpoint"
    table = _table("ads-table", (point,))
    table.protocol = "ads"
    snapshot = build_runtime_domain(
        farm_id="farm-a",
        revision="retest-ads",
        devices_source=(
            _device("ads-1", table="ads-table", model="ads-model", protocol="ads"),
        ),
        point_tables_source=(table,),
        enabled_ids=frozenset({"ads-1"}),
    )
    from core.domain import PointAccess

    assert snapshot.point_tables["ads-table"].points["active_power_setpoint"].access is (
        PointAccess.READ_WRITE
    )
