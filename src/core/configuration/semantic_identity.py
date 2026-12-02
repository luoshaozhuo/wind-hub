"""Canonical immutable IDs for current SQLite Device and PointTable semantics.

No synthetic YAML version numbers. IDs are deterministic over canonical
Protobuf resources, independent of Configuration's global revision.
"""

from __future__ import annotations

import hashlib

from google.protobuf.message import Message

from contracts import configuration_pb2 as pb


def _digest(resource: Message) -> str:
    return hashlib.sha256(
        resource.SerializeToString(deterministic=True)
    ).hexdigest()


def point_table_identity(table: pb.RuntimePointTable) -> str:
    """Content-address all point mappings, native types, engineering units and addresses."""
    if not table.table_name or not table.protocol or not table.points:
        raise ValueError("PointTable semantic identity requires a complete table")
    return "pt_" + _digest(table)


def device_config_identity(
    device: pb.RuntimeDevice, table: pb.RuntimePointTable
) -> str:
    """Invalidate the Device schema ID if device or PointTable content changes."""
    if device.point_table_name != table.table_name or device.protocol != table.protocol:
        raise ValueError("Device and PointTable identity do not match")
    digest = hashlib.sha256()
    digest.update(device.SerializeToString(deterministic=True))
    digest.update(bytes.fromhex(point_table_identity(table)[3:]))
    return "dev_" + digest.hexdigest()
