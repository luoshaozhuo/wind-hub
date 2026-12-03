"""DG grid physical inputs reject zero frequency/voltage; valid input unaffected."""

from __future__ import annotations

import pytest

from data_generator.application.model.inputs import validate_input, writable_inputs
from data_generator.domain.model import GeneratorError

pytestmark = pytest.mark.module


@pytest.mark.parametrize("point_id", ["grid_frequency_input", "grid_voltage_source"])
def test_zero_grid_value_is_rejected(point_id: str) -> None:
    spec = writable_inputs("grid")[point_id]
    with pytest.raises(GeneratorError):
        validate_input(0.0, spec)


@pytest.mark.parametrize("point_id", ["grid_frequency_input", "grid_voltage_source"])
def test_valid_grid_value_is_accepted(point_id: str) -> None:
    spec = writable_inputs("grid")[point_id]
    assert validate_input(1.0, spec) == 1.0
    assert validate_input(50.0, spec) == 50.0
