"""Shared IEC104 historical acquisition-column semantics.

Control ASDU entries remain in the immutable PointTable identity but do not
participate in monitoring GI samples or reliable Kafka/Storage wide rows.
"""

from __future__ import annotations

from contracts import configuration_pb2 as pb
from contracts.scalar_codec import decode_scalar


def historical_point_readable(protocol: str, point: pb.RuntimePoint) -> bool:
    """Select acquisition columns without changing the source PointTable."""
    if protocol != "iec104":
        return True
    kinds = {
        decode_scalar(field.value)
        for field in point.protocol_address_fields
        if field.column in {"type", "type_id"}
    }
    if len(kinds) > 1:
        raise ValueError("IEC104 point has conflicting ASDU type declarations")
    kind = next(iter(kinds), None)
    if kind is not None and not isinstance(kind, str):
        raise ValueError("IEC104 ASDU type must be a string")
    return kind is None or not kind.startswith("C_")
