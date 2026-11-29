"""Test-only configuration for the OEM Proface industrial PFR target candidate.

This stages only the OEM's existing configuration tables, never the PFR
target value. Actual FC16->FactoryPoints propagation needs live verification.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

PROFACE_SERVER_ID = 905
PROFACE_SET_ID = 905
PROFACE_PORT = 15491
TARGET_REGISTER = 46001
REGISTER_ADDRESS = f"1.4.{TARGET_REGISTER}"
REQUIRED_TARGET = "emsFreDst"


def build_proface_config(*, port: int = PROFACE_PORT) -> dict[str, Any]:
    """Define a single loopback-exposed, test-only OEM Modbus slave."""
    if not 1024 <= port <= 65535:
        raise ValueError("invalid isolated Proface port")
    return {
        "server": {
            "id": PROFACE_SERVER_ID,
            "server_ip": "0.0.0.0",
            "port": port,
            "server_name": "t05-pfr-industrial-test",
            "server_type": "MODBUSTCP",
            "set_id": PROFACE_SET_ID,
            "refresh_interval": 500,
        },
        "points": [
            {
                "id": 90501,
                "set_id": PROFACE_SET_ID,
                "device_id": "fp",
                "var_path": REQUIRED_TARGET,
                "data_type": "F",
                "point_name": "PFR target active power (kW)",
                "addr": REGISTER_ADDRESS,
                "high_bit": 1,
                "coe_in": 1.0,
            }
        ],
        "validated_runtime": False,
        "requires_oem_control_callback": "G.controlEvent -> MemorySet.allObjs['fp'].setData",
    }


def validate_config(config: dict[str, Any]) -> None:
    """Reject unexpected or unsafe scope expansion of this test fixture."""
    server = config.get("server")
    points = config.get("points")
    if not isinstance(server, dict) or not isinstance(points, list):
        raise ValueError("missing Proface server or points")
    if (
        server.get("id") != PROFACE_SERVER_ID
        or server.get("set_id") != PROFACE_SET_ID
        or server.get("server_type") != "MODBUSTCP"
        or server.get("port") != PROFACE_PORT
        or server.get("server_ip") != "0.0.0.0"
    ):
        raise ValueError("unexpected Proface service contract")
    if len(points) != 1 or points[0] != build_proface_config()["points"][0]:
        raise ValueError("only fp.emsFreDst is allowed for the input candidate")
    if config.get("validated_runtime") is not False:
        raise ValueError("configuration cannot claim unverified execution")


def render_sql(config: dict[str, Any]) -> str:
    """Stage metadata in an isolated DB; no dynamic algorithm values are set."""
    validate_config(config)
    return (
        "BEGIN;\n"
        "INSERT INTO proface_server "
        "(id, server_ip, port, server_name, server_type, set_id, refresh_interval) "
        "VALUES (905, '0.0.0.0', 15491, 't05-pfr-industrial-test', "
        "'MODBUSTCP', 905, 500);\n"
        "INSERT INTO proface_addr_set "
        "(id, set_id, device_id, var_path, data_type, point_name, addr, high_bit, coe_in) "
        "VALUES (90501, 905, 'fp', 'emsFreDst', 'F', "
        "'PFR target active power (kW)', '1.4.46001', 1, 1.0);\n"
        "COMMIT;\n"
    )


def validate_industrial_proof(path: Path) -> None:
    """Require two observed OEM FactoryPoint changes, not just FC16 ACK."""
    record = json.loads(path.read_text(encoding="utf-8"))
    if (
        record.get("verified_industrial_target_input") is not True
        or record.get("pfr_control_enabled") is not False
        or record.get("pfr_e2e_verified") is not False
        or record.get("fc16_register") != TARGET_REGISTER
    ):
        raise ValueError("PFR Proface input proof was not obtained with controls off")
    records = record.get("proof")
    if not isinstance(records, list) or len(records) != 2:
        raise ValueError("PFR input requires two independent measured transitions")
    values = [531.25, 623.5]
    for item, expected in zip(records, values, strict=True):
        if (
            not isinstance(item, dict)
            or item.get("sent_kw") != expected
            or item.get("oem_factory_changed") is not True
        ):
            raise ValueError("PFR input proof must verify actual FactoryPoint values")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Emit test-only OEM Proface configuration, not a PFR controller"
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3] / "run"
    for path in (args.output, args.manifest):
        if root.resolve() not in path.resolve().parents:
            raise ValueError("candidate outputs must be under isolated run/")
        if path.exists():
            raise FileExistsError(path)
    candidate = build_proface_config()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_sql(candidate), encoding="utf-8")
    args.manifest.write_text(
        json.dumps(candidate, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print("PROFACE_METADATA_STAGED; PFR_CONTROL_NOT_VERIFIED")


if __name__ == "__main__":
    main()
