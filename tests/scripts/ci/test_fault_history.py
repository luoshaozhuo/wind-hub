"""独立核对故障源隔离、异常品质、固定槽与尾部完整性。"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from tests.e2e.fault_history import assert_outage, compare_history, slot_bounds
from tests.support.qualification_stack import isolate_simulation


def test_isolated_simulation() -> None:
    services: dict[str, Any] = {
        role: (role, {"environment": {}}) for role in ("gateway_g2", "generator", "collector")
    }
    services["redis"] = ("redis", {"image": "local:redis", "volumes": ["business"]})
    isolate_simulation(services)
    for role in ("gateway_g2", "generator"):
        assert (
            services[role][1]["environment"]["WIND_HUB_DG_REDIS_ENDPOINT"]
            == "simulation-redis:6379"
        )
    assert not services["collector"][1]["environment"]
    name, spec = services["simulation_redis"]
    assert name != "redis" and "volumes" not in spec and "ports" not in spec


def test_protocol_loss_requires_bad_evidence() -> None:
    start = datetime.now(UTC)
    end = start + timedelta(seconds=7)
    row = {"time": start + timedelta(seconds=1), "quality": "BAD"}
    assert_outage([row], start, end)
    for rows in ([], [dict(row, quality="GOOD")], [dict(row, time=start)], [dict(row, time=end)]):
        with pytest.raises(AssertionError):
            assert_outage(rows, start, end)


def test_history_cannot_substitute_newer_equal_value() -> None:
    start = datetime.now(UTC)
    row = {"time": start, "quality": "GOOD", "value": 100.0, "device_id": "d", "point_id": "p"}
    assert compare_history([row], [row]) == {
        "matched": 1,
        "missing": 0,
        "extra": 0,
        "duplicates": 0,
    }
    assert compare_history([row], [row, row])["duplicates"] == 1
    variants: list[dict[str, Any]] = [
        {"time": start + timedelta(microseconds=1)},
        {"quality": "BAD", "value": None},
        {"point_id": "q"},
        {"device_id": "x"},
        {"value": 100.1},
    ]
    for changed in variants:
        assert compare_history([row], [{**row, **changed}])["missing"] == 1


def test_redis_window_keeps_all_planned_slots() -> None:
    start = datetime.fromisoformat("2027-01-02T15:11:39.161584+00:00")
    end = start + timedelta(seconds=7.090294)
    left, right = slot_bounds(start - timedelta(microseconds=149421), start, end)
    assert right - left == timedelta(milliseconds=7100)


def test_only_installed_unexpired_frames_supply_measurement() -> None:
    from contracts.ordered_values import micros
    from tests.e2e.fault_history import physical_matches

    start = datetime.now(UTC)
    stamp = micros(start) * 1000
    device = {"device_id": "WTG_SIM01", "point_id": "power"}
    accepted = {
        **device,
        "quality": "GOOD",
        "sample_id": "a",
        "raw": "42280000",
        "time": start,
        "received": start + timedelta(milliseconds=5),
    }
    delivery = {**device, "sequence": 1, "time": start, "value": 42.0}
    installed = {
        "port": 15321,
        "source": start.isoformat(),
        "read_ns": stamp + 500,
        "apply_ns": stamp + 800,
        "sequence": 1,
    }
    assert physical_matches([accepted], [delivery], [installed])[0]["candidates"] == [1]
    for invalid in [{"port": 15322}, {"sequence": 2}, {"apply_ns": stamp + 6000000}]:
        assert not physical_matches([accepted], [delivery], [{**installed, **invalid}])[0][
            "candidates"
        ]
    accepted["received"] = start + timedelta(milliseconds=500)
    assert not physical_matches([accepted], [delivery], [installed])[0]["candidates"]


def test_kafka_prefix_cannot_replace_or_repeat() -> None:
    from tests.e2e.fault_history import verify_offsets

    at = datetime.now(UTC)
    row = {"device_id": "d", "batch_id": "b", "time": at}
    line = f"K history 2 4 sha d protocol b {at.isoformat()} 10 id"

    def check(lines: list[str]) -> None:
        verify_offsets([row], lines, {("history", 2): 5}, at, at + timedelta(seconds=1))

    check([line, "KEND"])
    for evidence in (
        [line, line, "KEND"],
        [line.replace(" 4 ", " 5 "), "KEND"],
        [line.replace("protocol", "raw"), "KEND"],
        [line],
        ["KEND"],
    ):
        with pytest.raises(AssertionError):
            check(evidence)
