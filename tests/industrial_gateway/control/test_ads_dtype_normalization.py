"""Gateway normalizes native ADS Configuration scalar types before store creation."""

from __future__ import annotations

import pytest

from industrial_gateway.infrastructure.runtime_config import _gateway_scalar_type

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.parametrize(
    ("schema_type", "canonical"),
    [
        ("BOOL", "bool"),
        ("SINT", "int8"),
        ("USINT", "uint8"),
        ("INT", "int16"),
        ("UINT", "uint16"),
        ("DINT", "int32"),
        ("UDINT", "uint32"),
        ("LINT", "int64"),
        ("ULINT", "uint64"),
        ("REAL", "float32"),
        ("LREAL", "float64"),
        ("float32", "float32"),
    ],
)
def test_gateway_resolves_ads_native_schema_scalar(
    schema_type: str,
    canonical: str,
) -> None:
    assert _gateway_scalar_type("ads", schema_type) == canonical


def test_gateway_modbus_scalar_semantics_unchanged() -> None:
    assert _gateway_scalar_type("modbus", "float32") == "float32"


@pytest.mark.parametrize("unknown", ["STRING", "float128", "", "REALISH"])
def test_gateway_rejects_unsupported_ads_scalar(unknown: str) -> None:
    with pytest.raises(ValueError, match="unsupported"):
        _gateway_scalar_type("ads", unknown)
