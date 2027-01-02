"""独立反馈只使用目标变化后的新鲜读回。"""

import pytest

from scripts.deployment.station_feedback import WINDOW, Sample, classify

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.parametrize(
    ("wire", "prior", "after", "visible", "expected"),
    [
        (0, b"a", b"b", 301, "NO_UNIQUE_WRITE"),
        (110, b"b", b"b", 301, "PREEXISTING"),
        (110, b"a", b"c", 301, "DIFFERENT_NEXT_STEP"),
        (110, None, b"b", 301, "INVALID_MODEL"),
        (110, b"a", b"b", WINDOW + 100, "LATE_READ"),
        (110, b"a", b"b", WINDOW + 99, "OBSERVED"),
    ],
)
def test_boundary(
    wire: int, prior: bytes | None, after: bytes, visible: int, expected: str
) -> None:
    model: list[Sample] = [(80, prior), (200, after)]
    reads = [(120, 220, b"b"), (300, visible, b"b")]
    assert classify(100, wire, b"b", model, reads)[0] == expected


def test_stale_wrong_value_and_negative_latency_are_not_feedback() -> None:
    model: list[Sample] = [(80, b"a"), (200, b"b")]
    assert (
        classify(100, 110, b"b", model, [(101, 210, b"b"), (300, 200, b"b"), (301, 310, b"a")])[0]
        == "NO_READ"
    )
