"""IEC104 physical monitoring uses declared source units, not implicit wire casts."""

from __future__ import annotations

import pytest

from data_generator.application.physical_engine import _encode_iec104_physical
from data_generator.domain.model import GeneratorError

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.mark.parametrize(
    ("engineering", "expected"),
    [(0.0, 0), (1499.0, 1), (1501.0, 2), (-1499.0, -1), (32767000.0, 32767)],
)
def test_scaled_power_is_quantized_in_configured_native_units(
    engineering: float, expected: int
) -> None:
    metadata = {"iec104_scaled": {"scale": 1000.0, "offset": 0.0}}
    value = _encode_iec104_physical(engineering, metadata)
    assert type(value) is int
    assert value == expected


def test_scaled_power_obeys_declared_offset_and_even_tie_rounding() -> None:
    metadata = {"iec104_scaled": {"scale": 1000.0, "offset": 100.0}}
    assert _encode_iec104_physical(1600.0, metadata) == 2
    assert _encode_iec104_physical(2600.0, metadata) == 2


@pytest.mark.parametrize(
    ("value", "metadata"),
    [
        (32768000.0, {"iec104_scaled": {"scale": 1000.0, "offset": 0.0}}),
        (-32769000.0, {"iec104_scaled": {"scale": 1000.0, "offset": 0.0}}),
        (float("nan"), {"iec104_scaled": {"scale": 1.0, "offset": 0.0}}),
        (float("inf"), {"iec104_scaled": {"scale": 1.0, "offset": 0.0}}),
        (2.0, {"iec104_scaled": {"scale": 0.0, "offset": 0.0}}),
        (2.0, {"iec104_scaled": {"scale": -1.0, "offset": 0.0}}),
        (True, {"iec104_scaled": {"scale": 1.0, "offset": 0.0}}),
        ("5", {"iec104_scaled": {"scale": 1.0, "offset": 0.0}}),
    ],
)
def test_scaled_power_rejects_unencodable_values(
    value: object, metadata: dict[str, object]
) -> None:
    with pytest.raises(GeneratorError, match="IEC104 scaled measurement"):
        _encode_iec104_physical(value, metadata)  # type: ignore[arg-type]


@pytest.mark.parametrize(("value", "expected"), [(0, False), (1, True), (True, True)])
def test_single_point_maps_only_declared_boolean_states(value: int | bool, expected: bool) -> None:
    assert _encode_iec104_physical(value, {"iec104_single": True}) is expected


@pytest.mark.parametrize("value", [-1, 2, 0.0, 1.0, "1"])
def test_single_point_rejects_ambiguous_states(value: object) -> None:
    with pytest.raises(GeneratorError, match="boolean state"):
        _encode_iec104_physical(value, {"iec104_single": True})  # type: ignore[arg-type]


def test_other_protocol_physical_outputs_keep_original_precision() -> None:
    assert _encode_iec104_physical(1499.3, {"data_type": "float32"}) == 1499.3
