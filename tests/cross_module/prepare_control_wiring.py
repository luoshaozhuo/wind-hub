"""Provision the real DCEMS control routes in an isolated INT SQLite copy only.

The G1 industrial listener remains Modbus for every PLC protocol. Commander
targets are the physical G2 devices; no test directly writes PLC registers.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

_G1_TEMPLATE = "gateway:gw-g1-wtg"
_G1_SERVICE = "gateway-g1"
_COMMANDER_SERVICE = "commander-main"
_G2 = (
    ("iec104", "WTG_I104_SIM", "gateway-sim:gw-wtg-i104", 15022, "wind-plant-iec104"),
    ("ads", "WTG_ADS_SIM", "gateway-sim:gw-wtg-ads", 15023, "wind-plant-ads"),
)


def _row(db: sqlite3.Connection, statement: str, *values: object) -> sqlite3.Row:
    row = db.execute(statement, values).fetchone()
    if row is None:
        raise ValueError(f"missing isolated control configuration: {values!r}")
    return row


def _protocol(db: sqlite3.Connection, device_id: str) -> str:
    row = _row(db, "SELECT protocol FROM inst_device WHERE id=?", device_id)
    return str(row["protocol"])


def _has_point(db: sqlite3.Connection, device_id: str, point_id: str) -> bool:
    row = db.execute(
        "SELECT 1 FROM inst_device d "
        "JOIN dev_model m ON m.id=d.model_id "
        "JOIN pt_member pm ON pm.table_name=m.point_table_name "
        "WHERE d.id=? AND pm.point_name=?",
        (device_id, point_id),
    ).fetchone()
    return row is not None


def _put_gateway(
    db: sqlite3.Connection,
    *,
    name: str,
    interface_device: str,
    host: str,
    port: int,
    control: dict[str, Any],
) -> None:
    payload = json.dumps(control, separators=(",", ":"), sort_keys=True)
    wanted = (_G1_SERVICE, interface_device, host, port, payload, 1)
    existing = db.execute(
        "SELECT gateway_id, device_id, listen_host, listen_port, control, enabled "
        "FROM task_gateway WHERE id=?",
        (name,),
    ).fetchone()
    if existing is not None:
        actual = tuple(existing)
        assert (
            actual[:4] == wanted[:4] and actual[-1] == wanted[-1]
        ), f"conflicting existing G1 task: {name}"
        assert json.loads(actual[4]) == control, f"conflicting G1 control mapping: {name}"
        return
    db.execute(
        "INSERT INTO task_gateway "
        "(id,gateway_id,device_id,listen_host,listen_port,control,enabled,description) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (name, *wanted, "isolated E2E: invariant DCEMS Modbus G1 control"),
    )


def _put_commander(db: sqlite3.Connection, *, device_id: str, gateway_task_id: str) -> None:
    identity = f"commander-sim:{device_id}"
    wanted = (_COMMANDER_SERVICE, device_id, gateway_task_id, 1)
    existing = db.execute(
        "SELECT commander_id,device_id,gateway_task_id,enabled " "FROM task_commander WHERE id=?",
        (identity,),
    ).fetchone()
    if existing is not None:
        if tuple(existing) != wanted:
            raise ValueError(f"conflicting Commander route: {identity}")
        return
    db.execute(
        "INSERT INTO task_commander "
        "(id,commander_id,device_id,gateway_task_id,enabled,description) "
        "VALUES (?,?,?,?,?,?)",
        (identity, *wanted, "isolated E2E: physical G2 route"),
    )


def provision(
    db: sqlite3.Connection,
    *,
    generator_endpoint: str | None = None,
    generator_token_env: str | None = None,
) -> None:
    """Install and validate fixed DCEMS G1 and per-protocol G2 command routes."""
    db.row_factory = sqlite3.Row
    source = _row(
        db,
        "SELECT * FROM task_gateway WHERE id=? AND gateway_id=?",
        _G1_TEMPLATE,
        _G1_SERVICE,
    )
    interface_device = str(source["device_id"])
    if _protocol(db, interface_device) != "modbus":
        raise ValueError("G1 base interface must use the actual Modbus device model")
    if not _has_point(db, interface_device, "ctrlActPow"):
        raise ValueError("G1 49-point Modbus interface lacks ctrlActPow")
    control = json.loads(source["control"])
    if not control["enabled"] or control["target"]["kind"] != "commander":
        raise ValueError("G1 base command forwarding is not enabled")
    for protocol, device_id, g2_task, port, scenario in _G2:
        if _protocol(db, device_id) != protocol:
            raise ValueError(f"physical {device_id} does not have {protocol} protocol")
        if not _has_point(db, device_id, "active_power_setpoint"):
            raise ValueError(f"{device_id} has no physical active-power control point")
        if (
            db.execute(
                "SELECT 1 FROM task_gateway WHERE gateway_id=? AND listen_port=? " "AND id!=?",
                (_G1_SERVICE, port, f"gateway:gw-g1-wtg-{protocol}"),
            ).fetchone()
            is not None
        ):
            raise ValueError(f"G1 port {port} is already occupied")
        incoming = json.loads(json.dumps(control))
        incoming.pop("simulation", None)
        incoming["mappings"] = [
            {
                "variable_id": "ctrlActPow",
                "target_device_id": device_id,
                "target_point_id": "active_power_setpoint",
                "value_scale": 1000.0,
            }
        ]
        _put_gateway(
            db,
            name=f"gateway:gw-g1-wtg-{protocol}",
            interface_device=interface_device,
            host=str(source["listen_host"]),
            port=port,
            control=incoming,
        )
        g2 = _row(db, "SELECT * FROM task_gateway WHERE id=?", g2_task)
        if g2["device_id"] != device_id or g2["gateway_id"] != "gateway-g2":
            raise ValueError("G2 task does not own its physical device")
        outbound = json.loads(g2["control"])
        outbound["enabled"] = True
        outbound["target"] = control["target"]
        outbound["mappings"] = [
            {
                "variable_id": "active_power_setpoint",
                "target_point_id": "active_power_setpoint",
            }
        ]
        simulation = json.loads(json.dumps(control.get("simulation")))
        if not isinstance(simulation, dict):
            if not generator_endpoint or not generator_token_env:
                raise ValueError("G2 simulation endpoint and token reference are required")
            simulation = {
                "endpoint": generator_endpoint,
                "token_env": generator_token_env,
            }
        simulation["scenario_id"] = scenario
        outbound["simulation"] = simulation
        db.execute(
            "UPDATE task_gateway SET control=?, enabled=1 WHERE id=?",
            (json.dumps(outbound, separators=(",", ":"), sort_keys=True), g2_task),
        )
        _put_commander(db, device_id=device_id, gateway_task_id=g2_task)
    if db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("E2E control configuration has invalid foreign keys")
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("E2E control configuration failed SQLite integrity check")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated-db", type=Path, required=True)
    parser.add_argument("--generator-endpoint")
    parser.add_argument("--generator-token-env")
    args = parser.parse_args()
    path = args.isolated_db
    if path.is_symlink() or not path.is_file():
        raise ValueError("isolated SQLite must be an existing regular file")
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(Path("/tmp")):
        raise ValueError("control supply may only update a test-owned /tmp SQLite copy")
    with sqlite3.connect(resolved) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        try:
            provision(
                db,
                generator_endpoint=args.generator_endpoint,
                generator_token_env=args.generator_token_env,
            )
            db.commit()
        except BaseException:
            db.rollback()
            raise
    print(f"ISOLATED_CONTROL_WIRING_READY={resolved}")


if __name__ == "__main__":
    main()
