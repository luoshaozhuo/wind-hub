"""PFR contract gating: a mode bit never masquerades as a PFR target."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.third_party.dc_ems.audit_external_signals import SIGNALS
from tests.third_party.dc_ems.prepare_seed import load_mapping
from tests.third_party.dc_ems.prepare_t04_dcems_seed import MAPPING, SOURCE
from tests.third_party.dc_ems.prepare_t05_dcems_seed import build_t05_seed
from tests.third_party.dc_ems.t05_pfr_preflight import audit_pfr

pytestmark = pytest.mark.unit


def _seed() -> dict[str, Any]:
    original = json.loads(SOURCE.read_text(encoding="utf-8"))
    return build_t05_seed(original, load_mapping(MAPPING), "127.0.0.1", 15321, mode="agc")


def _contract() -> dict[str, Any]:
    return yaml.safe_load(SIGNALS.read_text(encoding="utf-8"))


def test_pfr_external_target_is_not_satisfied_by_auxiliary_mode_bit() -> None:
    result = audit_pfr(_seed(), _contract())
    assert result["status"] == "BLOCKED"
    assert result["mode_config_binding"] == "BOUND"
    assert result["mode_runtime_verified"] is False
    assert result["target_industrial_path"] == "UNPROVEN_FACTORY_INPUT"
    assert result["emsFreDst_declared_internal"] is True
    assert result["pfr_enabled_in_seed"] is False
    assert "pfr_target_power" in result["missing_required"]
    assert result["closed_loop_verified"] is False
    assert result["control_writes_performed"] is False


def test_fictitious_factory_address_does_not_create_real_producer() -> None:
    seed = _seed()
    seed["edgeaddrset"].append({"setId": 3, "varPath": "emsFreDst", "addr": "1.3.20"})
    assert audit_pfr(seed, _contract())["status"] == "BLOCKED"


def test_removed_pfr_device_makes_mode_unavailable() -> None:
    seed = _seed()
    seed["devices"] = [device for device in seed["devices"] if str(device.get("deviceType")) != "2"]
    result = audit_pfr(seed, _contract())
    assert result["status"] == "BLOCKED"
    assert any("deviceType2" in item for item in result["issues"])


def test_real_contract_file_is_read_only() -> None:
    path = Path(SIGNALS)
    original = path.read_bytes()
    audit_pfr(_seed(), _contract())
    assert path.read_bytes() == original


def test_test_only_proface_proof_contract_can_admit_pfr_mode(tmp_path: Path) -> None:
    """Unit fixture only: does not count as an actual OEM runtime proof."""
    seed = json.loads(SOURCE.read_text(encoding="utf-8"))
    prepared = build_t05_seed(seed, load_mapping(MAPPING), "127.0.0.1", 15321, mode="pfr")
    evidence = {
        "verified_industrial_target_input": True,
        "pfr_control_enabled": False,
        "pfr_e2e_verified": False,
        "fc16_register": 46001,
        "proof": [
            {"sent_kw": 531.25, "oem_factory_changed": True},
            {"sent_kw": 623.5, "oem_factory_changed": True},
        ],
    }
    path = tmp_path / "unit-fixture-only.json"
    path.write_text(json.dumps(evidence), encoding="utf-8")
    result = audit_pfr(prepared, _contract(), industrial_proof=path)
    assert result["status"] == "INPUT_CONTRACT_PRESENT"
    assert result["industrial_proof_verified"] is True
    assert result["mode_runtime_verified"] is False
    assert result["closed_loop_verified"] is False


def test_target_proof_does_not_enable_agc_seed_pfr(tmp_path: Path) -> None:
    evidence = {
        "verified_industrial_target_input": True,
        "pfr_control_enabled": False,
        "pfr_e2e_verified": False,
        "fc16_register": 46001,
        "proof": [
            {"sent_kw": 531.25, "oem_factory_changed": True},
            {"sent_kw": 623.5, "oem_factory_changed": True},
        ],
    }
    path = tmp_path / "unit-fixture-only.json"
    path.write_text(json.dumps(evidence), encoding="utf-8")
    result = audit_pfr(_seed(), _contract(), industrial_proof=path)
    assert result["status"] == "BLOCKED"
    assert any("PFR-specific enable flag" in item for item in result["issues"])
