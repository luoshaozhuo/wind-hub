"""从同一发行种子分别构建 INT、EM 和 D12 的隔离供给，不启动服务。"""

import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from scripts.deployment.align_dcems_seed import _contract, apply
from scripts.rehearse_configuration_schema import rehearse
from tests.cross_module.prepare_control_wiring import provision
from tests.cross_module.prepare_control_world import supply_control_world
from tests.e2e.provision_energy_manager import provision as provision_em
from tests.support.joint_runtime import install_evaluation
from tests.support.prepare_control_e2e_supply import create, vendor_data


def prepare(
    output: Path, *, reactive_unit: str | None = None, evaluation: Path | None = None
) -> None:
    root = Path(__file__).resolve().parents[2]
    seed = root / "deploy/windhub_configuration.sqlite3"
    vendor = root / "third_party/dc-ems/app/server/data.json"
    output.mkdir(mode=0o700)
    for name in ("int", "em", "d12"):
        (output / name).mkdir(mode=0o700)
    target = output / "int/configuration.sqlite3"
    rehearse(seed, target)
    apply(target, _contract(vendor))
    with sqlite3.connect(target) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        supply_control_world(db)
        from tests.support.simulation_tasks import publish_simulation

        publish_simulation(db)
        provision(db, feedback_points={"iec104": "active_power", "ads": "active_power"})
        if (
            db.execute("PRAGMA foreign_key_check").fetchone()
            or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
        ):
            raise ValueError("invalid isolated INT configuration")
        # 三条路径均由 DCEMS 经 Modbus 进入 G1，下游各自使用原生 PLC 协议。
        data = vendor_data(vendor, count=3)
        for protocol, server in zip(("modbus", "iec104", "ads"), data["edgeServers"], strict=True):
            endpoint = db.execute(
                "SELECT listen_port FROM task_gateway "
                "WHERE gateway_id='gateway-g1' AND enabled=1 AND device_id=?",
                ("DCEMS_G1_" + protocol.upper(),),
            ).fetchall()
            if len(endpoint) != 1 or endpoint[0][0] != server["port1"]:
                raise ValueError(f"INT {protocol} G1 endpoint mismatch")
    catalog = output / "int/data.json"
    catalog.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(catalog, 0o600)
    plan = json.loads(
        (root / "tests/e2e/energy_manager_plan.example.json").read_text(encoding="utf-8")
    )
    target = output / "em/configuration.sqlite3"
    provision_em(seed, target, plan)
    if evaluation is not None:
        try:
            with closing(sqlite3.connect(target)) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                install_evaluation(db, evaluation.read_bytes())
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    create(
        seed,
        output / "d12/configuration.sqlite3",
        vendor,
        output / "d12/data.json",
        reactive_unit=reactive_unit,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--reactive-unit", choices=("var", "kvar"), help="仅在已核实 DCEMS 无功单位后指定"
    )
    parser.add_argument(
        "--evaluation", type=Path, help="经核准的确定性 EnergyEvaluatorServiceConfig 二进制"
    )
    args = parser.parse_args()
    prepare(args.output, reactive_unit=args.reactive_unit, evaluation=args.evaluation)
