"""Regression for Storage's legal NOT_COLLECTED wide-row placeholders."""

from __future__ import annotations

import pytest

from storage_service.domain.quality_bitmap import PointQuality
from tests.e2e.test_three_exit import _storage_good_value

pytestmark = [pytest.mark.module, pytest.mark.functional]


class Scalar:
    def __init__(self, kind: str | None, value: int | float = 0) -> None:
        self._kind = kind
        if kind is not None:
            setattr(self, kind, value)

    def WhichOneof(self, name: str) -> str | None:  # noqa: N802
        assert name == "value"
        return self._kind


@pytest.mark.parametrize("kind,value", [("value_f64", 450.0), ("value_i64", -7), ("value_u64", 9)])
def test_good_sample_keeps_numeric_value(kind: str, value: int | float) -> None:
    assert _storage_good_value(Scalar(kind, value), PointQuality.GOOD) == value


def test_not_collected_placeholder_is_not_a_good_measurement() -> None:
    assert _storage_good_value(Scalar(None), PointQuality.NOT_COLLECTED) is None


def test_not_collected_must_not_hide_nonempty_values() -> None:
    with pytest.raises(AssertionError, match="NOT_COLLECTED"):
        _storage_good_value(Scalar("value_f64", 1.0), PointQuality.NOT_COLLECTED)


@pytest.mark.parametrize("quality", (PointQuality.BAD, PointQuality.UNCERTAIN))
def test_invalid_quality_cannot_be_used_as_good_evidence(quality: PointQuality) -> None:
    assert _storage_good_value(Scalar("value_f64", 1.0), quality) is None


def test_missing_good_value_cannot_be_counted() -> None:
    with pytest.raises(AssertionError):
        _storage_good_value(Scalar(None), PointQuality.GOOD)
