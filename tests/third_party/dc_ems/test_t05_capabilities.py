"""T05 admission contracts: never treat T04's manual control as plant AGC/AVC/PFR."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from tests.third_party.dc_ems.t05_capabilities import audit_seed

pytestmark = pytest.mark.unit


def _seed() -> dict[str, Any]:
    devices = [{"deviceId": f"WTG{index:02d}", "deviceType": "0"} for index in range(1, 11)]
    devices.extend(
        [
            {"deviceId": "SUBSTATION", "deviceType": "1"},
            {"deviceId": "PFR", "deviceType": "2"},
        ]
    )
    return {
        "emsConfig": [
            {"varPath": name, "val": "false"}
            for name in ("emsActPowerEnable", "emsReactPowerEnable", "bFreCtrlEnableFlag")
        ],
        "devices": devices,
        "edgeaddrset": [
            {"setId": 2, "varPath": "powAct"},
            {"setId": 2, "varPath": "powReact"},
            {"setId": 3, "varPath": "isFreMode"},
        ],
    }


def test_t04_isolated_seed_is_not_automatic_control_ready() -> None:
    result = audit_seed(_seed())
    assert result["status"] == "BLOCKED"
    assert result["controller_flags"] == {"agc": False, "avc": False, "pfr": False}
    assert result["execution_verified"] is False


def test_prerequisites_do_not_prove_execution() -> None:
    seed = _seed()
    for item in seed["emsConfig"]:
        item["val"] = "true"
    result = audit_seed(seed)
    assert result["status"] == "PREREQUISITES_PRESENT"
    assert result["execution_verified"] is False
    assert result["issues"] == []


@pytest.mark.parametrize(
    "field", ["emsActPowerEnable", "emsReactPowerEnable", "bFreCtrlEnableFlag"]
)
def test_missing_or_duplicate_flags_fail_closed(field: str) -> None:
    seed = _seed()
    seed["emsConfig"] = [entry for entry in seed["emsConfig"] if entry["varPath"] != field]
    assert audit_seed(seed)["status"] == "BLOCKED"
    seed["emsConfig"].extend([{"varPath": field, "val": "true"}] * 2)
    assert audit_seed(seed)["status"] == "BLOCKED"


def test_invalid_boolean_flag_value_blocks_admission() -> None:
    """非法开关值（非 true/false）必须拒绝准入并记录原因。"""
    seed = _seed()
    for item in seed["emsConfig"]:
        if item["varPath"] == "emsActPowerEnable":
            item["val"] = "yes"
    result = audit_seed(seed)
    assert result["status"] == "BLOCKED"
    assert any("invalid boolean setting" in reason for reason in result["issues"])
    assert result["execution_verified"] is False


def test_absent_substation_or_pfr_blocks_admission() -> None:
    seed = _seed()
    seed["devices"] = [device for device in seed["devices"] if device["deviceType"] != "1"]
    assert audit_seed(seed)["status"] == "BLOCKED"
    seed = _seed()
    seed["edgeaddrset"] = [
        point for point in seed["edgeaddrset"] if point["varPath"] != "isFreMode"
    ]
    assert audit_seed(seed)["status"] == "BLOCKED"


def test_ten_unique_turbine_identities_are_required() -> None:
    seed = _seed()
    seed["devices"][1]["deviceId"] = "WTG01"
    assert audit_seed(seed)["status"] == "BLOCKED"


def test_input_document_is_not_mutated() -> None:
    seed = _seed()
    original = deepcopy(seed)
    audit_seed(seed)
    assert seed == original


def test_real_t04_seed_remains_safe_when_present() -> None:
    seed_path = Path(__file__).resolve().parents[3] / "run" / "dcems-t04" / "server" / "data.json"
    if not seed_path.is_file():
        pytest.skip("NOT_RUN: isolated T04 seed not prepared")
    result = audit_seed(json.loads(seed_path.read_text(encoding="utf-8")))
    assert result["status"] == "BLOCKED"
    assert result["controller_flags"] == {"agc": False, "avc": False, "pfr": False}
