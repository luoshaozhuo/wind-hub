"""十机投入请求和分段计时的边界。"""

from pathlib import Path

import pytest

from scripts.deployment.station_bundle import _vendor
from scripts.deployment.station_controls import MODES, check_body, check_seed, request
from scripts.deployment.station_timing import assess, reconcile


def test_station_seed_and_requests() -> None:
    seed = _vendor(Path(__file__).resolve().parents[3], 10, simulate_remote=True)
    check_seed(seed)
    seed["devices"][1]["forbidenAct"] = True
    with pytest.raises(ValueError, match="禁控"):
        check_seed(seed)
    for name in MODES:
        for state in (True, False):
            assert check_body(request(name, state)) == name
    for body in (
        {"param": {"fc_emsActPowerEnable": 1}},
        {"emsActPowerEnable": True},
        {"param": {"fc_emsActPowerEnable": True, "fc_emsReactPowerEnable": True}},
    ):
        with pytest.raises(ValueError):
            check_body(body)


def test_missing_axis_and_expiry() -> None:
    rows = reconcile(
        ["a", "b", "c", "d"],
        [
            {"identity": "b", "accepted_ns": "0", "wire_ns": "99999999"},
            {"identity": "c", "accepted_ns": "0", "wire_ns": "100000000"},
            {"identity": "d", "accepted_ns": "0", "wire_ns": "30", "deadline_ns": "30"},
        ],
    )
    result = assess("commander", rows, 100)
    assert result["denominator"] == 4 and result["on_time"] == 1
    assert result["missing"] == ["a"] and result["late"] == ["c", "d"]
    with pytest.raises(ValueError):
        reconcile(["a"], rows)
    with pytest.raises(ValueError):
        reconcile(["a"], [rows[0]] * 2)
    with pytest.raises(ValueError):
        assess("em", [{"identity": "b", "slot_ns": "2", "submit_ns": "1"}], 200)
