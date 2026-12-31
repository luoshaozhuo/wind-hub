"""统一从当前 SQLite 快照投影物理点表，保证各业务模块的语义身份相同。"""

import sqlite3

from google.protobuf.internal.containers import RepeatedCompositeFieldContainer

from contracts import configuration_pb2 as pb

_POINT_EXTENSION_TABLES = {
    "ads": "pt_point_ext_ads",
    "iec104": "pt_point_ext_iec104",
    "modbus": "pt_point_ext_modbus",
}


def one(db: sqlite3.Connection, sql: str, *args: object) -> sqlite3.Row:
    value: sqlite3.Row | None = db.execute(sql, args).fetchone()
    if value is None:
        raise LookupError("missing required configuration resource")
    return value


def rows(db: sqlite3.Connection, sql: str, *args: object) -> list[sqlite3.Row]:
    return list(db.execute(sql, args))


def scalar(target: pb.ScalarField, column: str, value: object) -> None:
    target.column = column
    if isinstance(value, bool):
        target.value.bool_value = value
    elif isinstance(value, int):
        if value < 0:
            target.value.sint64_value = value
        else:
            target.value.uint64_value = value
    elif isinstance(value, float):
        target.value.double_value = value
    elif isinstance(value, str):
        target.value.string_value = value
    elif isinstance(value, bytes):
        target.value.bytes_value = value
    else:
        raise TypeError(f"unsupported SQLite value for {column}")


def point_tables(
    db: sqlite3.Connection,
    devices: list[sqlite3.Row],
    target: RepeatedCompositeFieldContainer[pb.RuntimePointTable],
) -> None:
    models = {}
    for device in devices:
        model = one(db, "SELECT * FROM dev_model WHERE id=?", device["model_id"])
        table_name = model["point_table_name"]
        table = one(db, "SELECT * FROM pt_table WHERE name=?", table_name)
        if device["protocol"] != table["protocol"]:
            raise ValueError("device protocol does not match its point table")
        models[table_name] = table
    for name in sorted(models):
        table = models[name]
        result = target.add()
        result.table_name = name
        result.protocol = table["protocol"]
        points = rows(
            db,
            """SELECT p.*, b.dtype AS business_dtype, b.unit AS business_unit,
                      ru.quantity AS raw_quantity, ru.symbol AS raw_unit_symbol,
                      ru.scale_to_base AS raw_scale_to_base,
                      ru.offset_to_base AS raw_offset_to_base,
                      bu.quantity AS business_quantity, bu.symbol AS business_unit_symbol,
                      bu.scale_to_base AS business_scale_to_base,
                      bu.offset_to_base AS business_offset_to_base
               FROM pt_member m
               JOIN pt_point p ON p.name=m.point_name AND p.set_id=m.point_set_id
               JOIN pt_business_point b ON b.name=p.business_point_name
               JOIN meta_unit ru ON ru.unit=p.raw_unit
               JOIN meta_unit bu ON bu.unit=b.unit
               WHERE m.table_name=? ORDER BY p.name,p.set_id""",
            name,
        )
        business_ids: set[str] = set()
        for point in points:
            if point["business_point_name"] in business_ids:
                raise ValueError("point table contains a duplicate business point mapping")
            business_ids.add(point["business_point_name"])
            item = result.points.add()
            item.point_name = point["name"]
            item.point_set_id = point["set_id"]
            item.business_point_name = point["business_point_name"]
            item.protocol = point["protocol"]
            item.raw_dtype = point["raw_dtype"]
            item.dtype = point["business_dtype"]
            item.raw_unit = point["raw_unit"]
            item.business_unit = point["business_unit"]
            item.raw_quantity = point["raw_quantity"]
            item.business_quantity = point["business_quantity"]
            item.raw_unit_symbol = point["raw_unit_symbol"]
            item.business_unit_symbol = point["business_unit_symbol"]
            item.raw_scale_to_base = point["raw_scale_to_base"]
            item.raw_offset_to_base = point["raw_offset_to_base"]
            item.business_scale_to_base = point["business_scale_to_base"]
            item.business_offset_to_base = point["business_offset_to_base"]
            item.scale = point["scale"]
            item.offset = point["offset"]
            if item.protocol != result.protocol:
                raise ValueError("point protocol does not match its point table")
            for group in rows(
                db,
                """SELECT "group" FROM pt_point_group
                   WHERE point_name=? AND point_set_id=? ORDER BY "group" """,
                item.point_name,
                item.point_set_id,
            ):
                item.point_groups.append(group["group"])
            extension = _POINT_EXTENSION_TABLES.get(item.protocol)
            if extension is None:
                raise ValueError("unsupported point protocol")
            record = one(
                db,
                f'SELECT * FROM "{extension}" WHERE point_name=? AND point_set_id=?',
                item.point_name,
                item.point_set_id,
            )
            for column in sorted(record.keys()):
                if column not in ("point_name", "point_set_id") and record[column] is not None:
                    scalar(item.protocol_address_fields.add(), column, record[column])


def devices(db: sqlite3.Connection, farm_id: str, groups: set[str]) -> list[sqlite3.Row]:
    # All table names and SQL identifiers are static; user values are parameters.
    all_rows = rows(db, "SELECT * FROM inst_device_view WHERE farm_id=? ORDER BY id", farm_id)
    if not groups:
        return []
    selected = [row for row in all_rows if row["group"] in groups]
    return selected


def device(db: sqlite3.Connection, row: sqlite3.Row, target: pb.RuntimeDevice) -> None:
    target.device_id = row["id"]
    target.farm_id = row["farm_id"]
    target.group = (
        row["group"]
        if "group" in tuple(row.keys())
        # 非采集服务还会引用未启用采集的接口设备，只从同场成员中补全显示组。
        else one(
            db,
            """SELECT COALESCE(NULLIF(v."group", ''), (
                   SELECT MIN(g.device_group) FROM dev_group_member g
                   WHERE g.farm_id=v.farm_id AND g.device_id=v.id
               ), '') FROM inst_device_view v WHERE v.id=?""",
            row["id"],
        )[0]
    )
    target.model_id = row["model_id"]
    target.protocol = row["protocol"]
    target.ip = row["ip"]
    target.port = row["port"]
    target.enabled = bool(row["enabled"])
    model = one(db, "SELECT * FROM dev_model WHERE id=?", target.model_id)
    target.device_type = model["device_type"]
    target.point_table_name = model["point_table_name"]
    extension = {
        "ads": "inst_dev_ext_ads",
        "iec104": "inst_dev_ext_iec104",
        "modbus": "inst_dev_ext_modbus",
    }.get(target.protocol)
    if extension is None:
        raise ValueError("unsupported device protocol")
    detail = one(db, f'SELECT * FROM "{extension}" WHERE device_id=?', target.device_id)
    for column in sorted(detail.keys()):
        if column != "device_id" and detail[column] is not None:
            scalar(target.protocol_parameters.add(), column, detail[column])
