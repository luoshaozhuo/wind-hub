"""OEM Proface PFR candidate must remain a metadata-only isolated fixture."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from tests.third_party.dc_ems.t05_pfr_proface_candidate import (
    PROFACE_PORT,
    build_proface_config,
    render_sql,
    validate_config,
    validate_industrial_proof,
)

pytestmark = pytest.mark.unit


def test_pfr_proface_targets_factory_point_with_industrial_modbus() -> None:
    candidate = build_proface_config()
    validate_config(candidate)
    assert candidate["server"]["port"] == PROFACE_PORT
    assert candidate["server"]["server_type"] == "MODBUSTCP"
    assert candidate["points"][0]["device_id"] == "fp"
    assert candidate["points"][0]["var_path"] == "emsFreDst"
    assert candidate["points"][0]["addr"] == "1.4.46001"
    assert candidate["validated_runtime"] is False


def test_proface_sql_changes_config_only_and_is_transactional() -> None:
    sql = render_sql(build_proface_config())
    assert sql.startswith("BEGIN;\n")
    assert sql.endswith("COMMIT;\n")
    assert "INSERT INTO proface_server " in sql
    assert "INSERT INTO proface_addr_set " in sql
    for forbidden in ("UPDATE ems_point", "UPDATE d_fp", "INSERT INTO cache_data"):
        assert forbidden not in sql


def test_reject_extra_or_unverified_proface_targets() -> None:
    original = build_proface_config()
    forged = deepcopy(original)
    forged["points"].append({**forged["points"][0], "var_path": "emsGridDispatchAct"})
    with pytest.raises(ValueError, match="only fp.emsFreDst"):
        validate_config(forged)
    forged = deepcopy(original)
    forged["validated_runtime"] = True
    with pytest.raises(ValueError, match="unverified"):
        validate_config(forged)
    forged = deepcopy(original)
    forged["server"]["port"] = 443
    with pytest.raises(ValueError, match="Proface service"):
        validate_config(forged)


def test_proface_port_must_be_nonprivileged() -> None:
    with pytest.raises(ValueError, match="invalid"):
        build_proface_config(port=443)


def test_industrial_proof_requires_two_real_factory_updates(tmp_path: Path) -> None:
    payload = {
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
    path.write_text(json.dumps(payload), encoding="utf-8")
    validate_industrial_proof(path)
    damaged = deepcopy(payload)
    damaged["proof"][1]["oem_factory_changed"] = False
    path.write_text(json.dumps(damaged), encoding="utf-8")
    with pytest.raises(ValueError, match="actual FactoryPoint"):
        validate_industrial_proof(path)
