"""T05 plant-control admission: inspect the isolated DCEMS seed without enabling control."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

CONTROL_FLAGS = {
    "agc": "emsActPowerEnable",
    "avc": "emsReactPowerEnable",
    "pfr": "bFreCtrlEnableFlag",
}
AUXILIARY_TYPES = {"substation": "1", "pfr": "2"}


def audit_seed(seed: dict[str, Any]) -> dict[str, Any]:
    """Report observed control prerequisites, never infer execution from flag names."""
    configs = seed.get("emsConfig")
    devices = seed.get("devices")
    addresses = seed.get("edgeaddrset")
    if not isinstance(configs, list) or not isinstance(devices, list):
        raise ValueError("DCEMS seed requires emsConfig and devices arrays")
    if not isinstance(addresses, list):
        raise ValueError("DCEMS seed requires edgeaddrset array")

    flags: dict[str, bool] = {}
    reasons: list[str] = []
    for capability, name in CONTROL_FLAGS.items():
        rows = [entry for entry in configs if entry.get("varPath") == name]
        if len(rows) != 1:
            flags[capability] = False
            reasons.append(f"{name}: expected exactly one setting, found {len(rows)}")
            continue
        value = str(rows[0].get("val", "")).strip().lower()
        if value not in {"true", "false"}:
            reasons.append(f"{name}: invalid boolean setting")
        flags[capability] = value == "true"

    turbines = [str(d.get("deviceId")) for d in devices if str(d.get("deviceType")) == "0"]
    expected = {f"WTG{index:02d}" for index in range(1, 11)}
    if len(turbines) != 10 or set(turbines) != expected:
        reasons.append("ten independent WTG01..WTG10 turbine identities are required")

    auxiliary: dict[str, bool] = {}
    for capability, kind in AUXILIARY_TYPES.items():
        candidates = [d for d in devices if str(d.get("deviceType")) == kind]
        auxiliary[capability] = len(candidates) == 1
        if not auxiliary[capability]:
            reasons.append(f"{capability}: exactly one auxiliary device is required")

    addresses_by_set: dict[str, set[str]] = {}
    for point in addresses:
        addresses_by_set.setdefault(str(point.get("setId")), set()).add(str(point.get("varPath")))
    for kind, required in (("2", {"powAct", "powReact"}), ("3", {"isFreMode"})):
        if not required <= addresses_by_set.get(kind, set()):
            reasons.append(f"auxiliary address set {kind} lacks {sorted(required)}")

    for capability, enabled in flags.items():
        if not enabled:
            reasons.append(f"{capability}: automatic controller disabled in seed")

    return {
        "status": "BLOCKED" if reasons else "PREREQUISITES_PRESENT",
        "controller_flags": flags,
        "turbine_count": len(turbines),
        "auxiliary_devices": auxiliary,
        "issues": reasons,
        "execution_verified": False,
        "note": (
            "PREREQUISITES_PRESENT never proves DCEMS AGC/AVC/PFR control execution; "
            "a separately observed industrial-protocol closed loop is mandatory."
        ),
    }


def main() -> int:
    """Emit a machine-readable admission record; nonzero means control is blocked."""
    parser = argparse.ArgumentParser(description="Read-only T05 DCEMS plant-control preflight")
    parser.add_argument("--seed", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit_seed(json.loads(args.seed.read_text(encoding="utf-8")))
    encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output is None:
        print(encoded, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    return 2 if result["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
