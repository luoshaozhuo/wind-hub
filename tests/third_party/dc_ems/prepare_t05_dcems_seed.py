"""Generate a T05-only DCEMS seed; leave the vendor seed and T04 seed intact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tests.third_party.dc_ems.auxiliary_seed import append_auxiliary_devices
from tests.third_party.dc_ems.prepare_seed import load_mapping
from tests.third_party.dc_ems.prepare_t04_dcems_seed import (
    MAPPING,
    SOURCE,
    build_t04_seed,
)
from tests.third_party.dc_ems.t05_capabilities import audit_seed

ROOT = Path(__file__).resolve().parents[3]
FLAGS = {
    "agc": "emsActPowerEnable",
    "avc": "emsReactPowerEnable",
    "pfr": "bFreCtrlEnableFlag",
}


def build_t05_seed(
    original: dict[str, Any],
    mapping: dict[str, dict[str, str]],
    host: str,
    port: int,
    *,
    mode: str,
) -> dict[str, Any]:
    """Enable exactly one OEM controller, with all competing controls off."""
    if mode not in FLAGS:
        raise ValueError("T05 mode must be agc, avc or pfr")
    seed = append_auxiliary_devices(build_t04_seed(original, mapping, host, port))
    required = {"emsActPowerEnable", "emsReactPowerEnable", "bFreCtrlEnableFlag"}
    rows = [row for row in seed["emsConfig"] if row.get("varPath") in required]
    if len(rows) != 3 or {row["varPath"] for row in rows} != required:
        raise ValueError("T05 seed requires exactly three controller enable flags")
    for row in rows:
        row["val"] = "true" if row["varPath"] == FLAGS[mode] else "false"
    # The OEM FACTORY dispatch path consumes these exact ems_config values.
    # Never rely on the vendor's 50 MW / -2 Mvar default factory targets.
    #
    # Deadband: vendor default fCtrlPowerRange=1000 kW blocks thin dispatch for a
    # 900 kW FACTORY target (adjust < deadband → thinNoDispatch). Switch to the
    # ratio mode already present in the seed (fCtrlPowerRangeRatio=1.02) so
    # calDispatchDeadband yields max(actSend*(1-1.02), 0.1)=0.1 kW.
    factory = {
        "dispatchTypeAct": "0",
        "dispatchTypeReAct": "0",
        "iCtrlAGCAdmin": "2",
        "iCtrlAVCAdmin": "2",
        "fCtrlActPower": "900",
        "fCtrlReaPower": "200",
        "actInertiaModeEnable": "false",
        "freReactModEnable": "false",
        "iCtrlPowerRangePoint": "1",
        "fCtrlPowerRange": "1.02",
        # Reactive deadband: vendor default fCtrlReaPowerRange=1000 kvar blocks
        # thin/react dispatch for a 200 kvar FACTORY target.
        "iCtrlReaPowerRangePoint": "1",
        "fCtrlReaPowerRange": "1.02",
        # Improved reactive allocator uses actual Q sum (often ~0 on a cold plant).
        # Slope mode allocates from emsReactLimitTop (theory Q = P * fcReaPowerRatio)
        # so the first dispatch can produce non-zero setpoints.
        "iCtrlReaLogicPoint": "1",
    }
    for name, value in factory.items():
        matches = [row for row in seed["emsConfig"] if row.get("varPath") == name]
        if len(matches) != 1:
            raise ValueError(f"missing or duplicate FACTORY configuration: {name}")
        matches[0]["val"] = value
    # Physical DG running_status is 0/1, but OEM calRunState requires
    # emsWorkMode==32 for grid-connected generation. Apply the DCEMS edgeaddrset
    # coefficient on ingest (G.flusher: val*coe) so 1→32 and 0→0. T04 keeps coe
    # unset and must not be changed.
    work_mode_rows = [row for row in seed["edgeaddrset"] if row.get("varPath") == "emsWorkMode"]
    if len(work_mode_rows) != 1:
        raise ValueError("T05 seed requires exactly one emsWorkMode address row")
    work_mode_rows[0]["coe"] = 32
    # Factory sample machine (isSample) is forced to capacity on every thick/thin
    # pass (emsRun=4), which breaks the plant-total 900 kW FACTORY contract.
    for device in seed["devices"]:
        if str(device.get("deviceType")) == "0":
            device["isSample"] = False
    # Thin-up requires diffPitchAngle = blade1 - minBlade > 0.01. The T05 delivery
    # maps both points from the same physical pitch_angle_1, so the OEM would
    # always take the pull-down branch. Offset the min-blade ingest by -0.5° via
    # the DCEMS edgeaddrset plus (val+plus) so thin-up can raise setpoints.
    min_blade_rows = [
        row for row in seed["edgeaddrset"] if row.get("varPath") == "emsMinBladeAngle"
    ]
    if len(min_blade_rows) != 1:
        raise ValueError("T05 seed requires exactly one emsMinBladeAngle address row")
    min_blade_rows[0]["plus"] = -0.5
    if not seed.get("devices") or len(seed["devices"]) != 12:
        raise ValueError("T05 seed must contain ten turbines and two auxiliaries")
    return seed


def write_reactive_status_cache(seed: dict[str, Any], seed_path: Path) -> Path:
    """Emit OEM cacheFile.json so emsReactPowerSetStatus.val is non-null.

    WindTurbo.emsReactPowerSetStatus is constructed as ``new Value<>(0)`` which
    only sets typDef; val stays null until update(). ReactFun.writeCtrl then
    unboxes ``getVal() == 1`` inside a CompletableFuture, NPEs, and dealFutures
    swallows the error — repower() never runs and no FC16 frames appear.
    loadCacheData() at boot applies turbo.setData(varPath, curVal) which calls
    Value.update(0) and makes the comparison safe (0 != 1 → skip status write,
    then repower proceeds).
    """
    turbines = [
        str(d["deviceId"]) for d in seed.get("devices", []) if str(d.get("deviceType")) == "0"
    ]
    if len(turbines) != 10:
        raise ValueError("cacheFile requires exactly ten WTG devices")
    cache_path = seed_path.parent / "cacheFile.json"
    if cache_path.exists():
        raise FileExistsError(cache_path)
    payload = {
        "data": [
            {
                "id": None,
                "deviceId": device_id,
                "varPath": "emsReactPowerSetStatus",
                "curVal": "0",
                "cacheTime": None,
            }
            for device_id in turbines
        ]
    }
    cache_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    cache_path.chmod(0o600)
    return cache_path


def audit_mode(seed: dict[str, Any], mode: str) -> dict[str, Any]:
    """Stage-specific admission: AGC and AVC run separately; PFR remains off."""
    if mode not in FLAGS:
        raise ValueError("unsupported T05 control mode")
    snapshot = audit_seed(seed)
    flags = snapshot["controller_flags"]
    expected = {
        "agc": mode == "agc",
        "avc": mode == "avc",
        "pfr": mode == "pfr",
    }
    structural = [
        issue
        for issue in snapshot["issues"]
        if "automatic controller disabled in seed" not in issue
    ]
    if flags != expected:
        structural.append("controller enable flags do not match single-mode T05 contract")
    snapshot["mode"] = mode
    snapshot["required_flags"] = expected
    snapshot["issues"] = structural
    snapshot["status"] = "PREREQUISITES_PRESENT" if not structural else "BLOCKED"
    snapshot["execution_verified"] = False
    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare an isolated T05 AGC/AVC/PFR seed")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=tuple(FLAGS), required=True)
    parser.add_argument("--gateway-host", default="host.docker.internal")
    parser.add_argument("--gateway-port", type=int, default=15321)
    args = parser.parse_args()
    output = args.output.resolve()
    if (ROOT / "run").resolve() not in output.parents:
        raise ValueError("T05 seed output must remain under wind-hub run/")
    if output.exists():
        raise FileExistsError(output)
    original = json.loads(SOURCE.read_text(encoding="utf-8"))
    seed = build_t05_seed(
        original,
        load_mapping(MAPPING),
        args.gateway_host,
        args.gateway_port,
        mode=args.mode,
    )
    admission = audit_mode(seed, args.mode)
    if admission["status"] != "PREREQUISITES_PRESENT":
        raise ValueError(f"T05 seed admission failed: {admission['issues']}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(seed, handle, indent=2, ensure_ascii=False)
    output.chmod(0o600)
    cache = write_reactive_status_cache(seed, output)
    print(output)
    print(cache)


if __name__ == "__main__":
    main()
