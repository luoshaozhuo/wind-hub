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


def test_first_sample_is_distinct_from_first_match() -> None:
    from scripts.deployment.station_feedback import first_sample

    slots = [100, 200, WINDOW + 100]
    assert first_sample(slots, 150, 100, WINDOW + 100) == (200, "LATER_MATCH")
    assert first_sample(slots, 201, 100, WINDOW + 100) == (WINDOW + 100, "FIRST_LATE")
    assert first_sample(slots, 101, 100, 200) == (200, "FIRST_MATCH")
    assert first_sample(slots, 101, 100, 0) == (200, "NO_MATCH")
    assert first_sample([], 101, 100, 200) == (0, "NO_SLOT")


def test_scoped_event_pages() -> None:
    from contracts import energy_evaluator_pb2 as ee
    from scripts.deployment.station_replay import event_pages

    def fetch(query: ee.EventQuery) -> ee.EventPage:
        assert query.scope.window.start.ToMicroseconds() == 100
        assert query.scope.window.end.ToMicroseconds() == 200
        last = bool(query.page_token)
        page = ee.EventPage(snapshot="s", total=2, next_page_token="" if last else "second")
        event = page.items.add(target_id="WTG_SIM01")
        event.key.farm_id = "simulation"
        event.key.result_id = "b" if last else "a"
        event.window.start.FromMicroseconds(199 if last else 100)
        return page

    assert len(event_pages(fetch, "WTG_SIM01", 100, 200)) == 2

    def invalid(query: ee.EventQuery) -> ee.EventPage:
        page = fetch(query)
        if query.page_token:
            page.items[0].window.start.FromMicroseconds(200)
        return page

    with pytest.raises(ValueError, match="越界"):
        event_pages(invalid, "WTG_SIM01", 100, 200)
