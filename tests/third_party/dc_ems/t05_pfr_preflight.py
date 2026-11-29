"""T05-C PFR input admission; never substitute mode enable for frequency control.

The vendor PFR algorithm consumes FactoryPoints.emsFreDst (kW). A Modbus
isFreMode bit alone cannot supply that target or prove a frequency response.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

from tests.third_party.dc_ems.audit_external_signals import SIGNALS, audit
from tests.third_party.dc_ems.t05_capabilities import audit_seed
from tests.third_party.dc_ems.t05_pfr_proface_candidate import validate_industrial_proof

REQUIRED_INPUTS = ("pfr_mode", "pfr_target_power")


def audit_pfr(
    seed: dict[str, Any],
    contract: dict[str, Any],
    *,
    industrial_proof: Path | None = None,
) -> dict[str, Any]:
    """Verify PFR's real producer requirements without enabling any controls."""
    source = audit(seed, contract)
    by_id = {entry["id"]: entry["status"] for entry in source["records"]}
    proof_verified = False
    if industrial_proof is not None:
        validate_industrial_proof(industrial_proof)
        proof_verified = True
    if proof_verified and by_id.get("pfr_target_power") == "UNPROVEN_FACTORY_INPUT":
        by_id["pfr_target_power"] = "PROVEN_OEM_PROFACE_MODBUS"
    acceptable = {"BOUND", "PROVEN_OEM_PROFACE_MODBUS"}
    missing = [name for name in REQUIRED_INPUTS if by_id.get(name) not in acceptable]
    # The OEM PFR target is a FactoryPoint, not a Modbus input register.
    # An externally approved producer must be audited as an actual source:
    # merely adding a matching varPath to edgeaddrset never closes the gap.
    mode_bound = by_id.get("pfr_mode") == "BOUND"
    target_bound = by_id.get("pfr_target_power") in acceptable
    internal = {str(point.get("varPath")) for point in seed.get("emsPoint", [])}
    prerequisites = audit_seed(seed)
    pfr_device = prerequisites["auxiliary_devices"]["pfr"]
    mode_point = [
        p
        for p in seed.get("edgeaddrset", [])
        if p.get("varPath") == "isFreMode" and str(p.get("setId")) == "3"
    ]
    issues: list[str] = []
    if not pfr_device or len(mode_point) != 1 or not mode_bound:
        issues.append("PFR deviceType2 / addrSet3.isFreMode mode path not closed")
    if not target_bound:
        issues.append("emsFreDst lacks a verified real industrial-protocol producer")
    if proof_verified and not prerequisites["controller_flags"]["pfr"]:
        issues.append("PFR-specific enable flag is false; proof is only for target input")
    if "pfr_delta_power" in by_id and by_id["pfr_delta_power"] != "BOUND":
        # DeltaP is optional when the OEM computes it internally; record the gap,
        # but do not treat a bogus source as a valid optional input.
        optional_gap = ["emsDeltapValue optional external source not verified"]
    else:
        optional_gap = []
    return {
        "status": "BLOCKED" if issues else "INPUT_CONTRACT_PRESENT",
        "mode_config_binding": by_id.get("pfr_mode", "MISSING"),
        "mode_runtime_verified": False,
        "industrial_proof_verified": proof_verified,
        "target_industrial_path": by_id.get("pfr_target_power", "MISSING"),
        "emsFreDst_declared_internal": "emsFreDst" in internal,
        "missing_required": missing,
        "issues": issues,
        "optional_gaps": optional_gap,
        "pfr_enabled_in_seed": prerequisites["controller_flags"]["pfr"],
        "closed_loop_verified": False,
        "control_writes_performed": False,
        "note": (
            "A PFR mode bit or a cached internal FactoryPoint is not an "
            "industrial producer for emsFreDst. Actual ten-WTG FC16, Commander, "
            "DG APPLIED, physical power and recovery evidence remain mandatory."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only T05-C OEM PFR input audit")
    parser.add_argument("--seed", type=Path, required=True)
    parser.add_argument("--contract", type=Path, default=SIGNALS)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--proface-proof", type=Path)
    args = parser.parse_args()
    result = audit_pfr(
        json.loads(args.seed.read_text(encoding="utf-8")),
        yaml.safe_load(args.contract.read_text(encoding="utf-8")),
        industrial_proof=args.proface_proof,
    )
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False))
    if result["status"] != "INPUT_CONTRACT_PRESENT":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
