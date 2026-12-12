"""Frozen OEM control-boundary facts without legacy wind-hub YAML loaders.

These static checks are not proof of an enabled AGC/AVC/PFR closed loop.
The official vendor distribution remains immutable.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from data_generator.application.model.inputs import writable_inputs

pytestmark = [pytest.mark.module]

_VENDOR_SEED = (
    Path(__file__).resolve().parents[2] / "third_party" / "dc-ems" / "app" / "server" / "data.json"
)
_EXPECTED_OUTPUTS = {
    "ctrlActPow": ("holding", 41557, "F"),
    "ctrlReActPow": ("holding", 41555, "F"),
    "emsActPowerSetInertia": ("holding", 41559, "F"),
    "emsReactPowerSetStatusWrite": ("holding", 41561, "I"),
    "emsActPowerChangeRate": ("holding", 41563, "F"),
    "emsActCtrlMode": ("holding", 41565, "I"),
    "ctrlStart": ("coil", 12808, "B"),
    "ctrlStop": ("coil", 12809, "B"),
    "ctrlReset": ("coil", 12810, "B"),
}
_FACTORY_INPUTS = frozenset(
    {
        "emsGridDispatchAct",
        "emsGridDispatchReact",
        "emsFreDst",
        "emsDeltapValue",
    }
)


def _controls() -> dict[str, dict[str, object]]:
    data = json.loads(_VENDOR_SEED.read_text(encoding="utf-8"))
    return {
        str(point["varPath"]): point for point in data["edgeaddrset"] if point.get("isCtrl") is True
    }


def test_oem_device_control_addresses_have_not_drifted() -> None:
    """The released OEM register map, not an old wind-hub configuration, is authoritative."""
    controls = _controls()
    assert set(controls) == set(_EXPECTED_OUTPUTS)
    for name, (area, offset, data_type) in _EXPECTED_OUTPUTS.items():
        item = controls[name]
        slave, group, address = str(item["addr"]).split(".")
        assert int(slave) == 1, name
        assert int(address) == offset, name
        assert {"0": "coil", "4": "holding"}[group] == area, name
        assert item["dataType"] == data_type, name
        # OEM holding-register words use highBit=0; command coils use highBit=1.
        assert item["highBit"] == (0 if area == "holding" else 1), name


def test_factory_agc_avc_pfr_inputs_are_not_device_write_registers() -> None:
    assert _FACTORY_INPUTS.isdisjoint(_controls())


def test_generator_device_setpoints_are_typed_but_not_proof_of_oem_control() -> None:
    specifications = writable_inputs("wtg")
    assert specifications["active_power_setpoint"].unit == "watt"
    assert specifications["reactive_power_setpoint"].unit == "var"
    for name in ("active_power_setpoint", "reactive_power_setpoint"):
        assert specifications[name].data_type == "float32"
