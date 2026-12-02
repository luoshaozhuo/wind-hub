"""Immutable Delivery identity independent of YAML and template names."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DeliveryDefinition:
    delivery_id: str
    sink_id: str
    channel: str
    desired_state: str
