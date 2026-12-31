"""Canonical immutable IDs for current SQLite Device and PointTable semantics.

No synthetic YAML version numbers. IDs are deterministic over canonical
Protobuf resources, independent of Configuration's global revision.
"""

from __future__ import annotations

import hashlib

from google.protobuf.message import Message

from contracts import configuration_pb2 as pb


def _digest(resource: Message) -> str:
    return hashlib.sha256(resource.SerializeToString(deterministic=True)).hexdigest()


def point_table_identity(table: pb.RuntimePointTable) -> str:
    """Content-address all point mappings, native types, engineering units and addresses."""
    if not table.table_name or not table.protocol or not table.points:
        raise ValueError("PointTable semantic identity requires a complete table")
    return "pt_" + _digest(table)


def device_config_identity(device: pb.RuntimeDevice, table: pb.RuntimePointTable) -> str:
    """Invalidate the Device schema ID if device or PointTable content changes."""
    if device.point_table_name != table.table_name or device.protocol != table.protocol:
        raise ValueError("Device and PointTable identity do not match")
    digest = hashlib.sha256()
    digest.update(device.SerializeToString(deterministic=True))
    digest.update(bytes.fromhex(point_table_identity(table)[3:]))
    return "dev_" + digest.hexdigest()


def delivery_table(table: pb.RuntimePointTable, group: str) -> pb.RuntimePointTable:
    """按源点序冻结可读列。完整点集沿用原语义摘要。"""
    from core.configuration.iec104_history import historical_point_readable

    if group == "all":
        group = "acquisition"
    readable = [p for p in table.points if historical_point_readable(table.protocol, p)]
    selected = [p for p in readable if group in p.point_groups]
    if not selected:
        raise ValueError("分发点组没有可读测点")
    if len(selected) == len(readable):
        return table
    result = pb.RuntimePointTable()
    result.CopyFrom(table)
    del result.points[:]
    result.points.extend(selected)
    return result
