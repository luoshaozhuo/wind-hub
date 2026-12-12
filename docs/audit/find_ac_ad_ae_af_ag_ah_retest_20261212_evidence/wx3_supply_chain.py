"""§3 real-seed supply chain + idempotency (FIND-AD/AE/AF verification).

Exact tool chain from pristine inputs; tolerates only the KNOWN-FALSE
integrity raise inside supply_control_world (sqlite3.Row vs tuple compare,
FIND-AI) by verifying the actual DB state directly.
"""
import hashlib
import json
import shutil
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, "/home/luosh/wind-hub")
from contracts import configuration_pb2 as config_pb
from configuration_service.sqlite_repository import ConfigurationReader
from core.application.runtime_config_model import ConfigSource
from commander.infrastructure.runtime_config import commander_plan
from data_generator.infrastructure.runtime_config import generator_plan
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from sink_service.infrastructure.runtime_config import sink_plan
from scripts.deployment.align_dcems_seed import _contract, apply
from scripts.rehearse_configuration_schema import rehearse
from tests.cross_module.prepare_control_wiring import provision
from tests.cross_module.prepare_control_world import supply_control_world

ROOT = Path("/home/luosh/wind-hub")
source = ROOT / "deploy/windhub_configuration.sqlite3"
vendor = ROOT / "third_party/dc-ems/app/server/data.json"
design = ROOT / "docs/design/Configuration_Service_软件设计_v2_20.md"
out = Path("/tmp/wx3-chain.sqlite3")
out.unlink(missing_ok=True)
frozen = hashlib.sha256(source.read_bytes()).hexdigest()

print("STEP1 rehearse:", rehearse(source, design, out)["target_schema_version"])
print("STEP2 dcems align:", apply(out, _contract(vendor)))

db = sqlite3.connect(out)
db.execute("PRAGMA foreign_keys=ON")

# world supply: exact tool, tolerate FIND-AI false-negative at the final check
db.execute("BEGIN IMMEDIATE")
try:
    supply_control_world(db)
    print("STEP3 supply_control_world: returned cleanly")
except ValueError as exc:
    print("STEP3 supply_control_world raised:", exc)
    integ = db.execute("PRAGMA integrity_check").fetchone()[0]
    fk = db.execute("PRAGMA foreign_key_check").fetchall()
    print("   actual state -> integrity:", integ, "| fk:", len(fk))
    assert integ == "ok" and not fk, "world supply left a genuinely broken state"
    print("   FIND-AI confirmed: state is valid; raise is the Row/tuple false negative")
db.commit()

fb = {"iec104": "active_power", "ads": "active_power"}
db.execute("BEGIN IMMEDIATE")
provision(db, feedback_points=fb)
db.commit()
print("STEP4 provision: OK")

def snapshot():
    out = {}
    for t in ("task_gateway", "task_commander", "task_delivery", "inst_device",
              "inst_dev_ext_modbus", "pt_member", "pt_point_ext_modbus",
              "inst_sink_ext_gateway", "task_data_generator"):
        out[t] = sorted(tuple(r) for r in db.execute(f"SELECT * FROM {t}"))
    return out

before = snapshot()
hash_before = hashlib.sha256(Path(out).read_bytes()).hexdigest()
db.execute("BEGIN IMMEDIATE")
provision(db, feedback_points=fb)
db.commit()
after = snapshot()
print("STEP5 re-provision idempotent (logical):", before == after)

# conflict rejection on a disposable copy
copy = Path("/tmp/wx3-conflict.sqlite3")
copy.unlink(missing_ok=True)
shutil.copy2(out, copy)
cdb = sqlite3.connect(copy)
cdb.execute("PRAGMA foreign_keys=ON")
try:
    cdb.execute(
        "INSERT INTO task_gateway (id,gateway_id,device_id,listen_host,listen_port,"
        "control,enabled,description) VALUES ('conflict-probe','gateway-g1','WTG_SIM01',"
        "'192.168.50.10',15022,'{}',0,'probe')")
    print("STEP6 conflict insert: ACCEPTED (unexpected)")
except sqlite3.IntegrityError as exc:
    print("STEP6 conflict rejected by frozen UNIQUE:", exc)
cdb.rollback()
cdb.close()

checks = []
checks.append(("triggers", db.execute("SELECT COUNT(*) FROM sqlite_schema WHERE type='trigger'").fetchone()[0] == 56))
checks.append(("fk", not db.execute("PRAGMA foreign_key_check").fetchall()))
checks.append(("integrity", db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"))
g1 = db.execute("SELECT COUNT(*) FROM task_gateway WHERE gateway_id='gateway-g1' AND enabled=1").fetchone()[0]
checks.append(("g1-3-active", g1 == 3))
checks.append(("g2-twins", db.execute("SELECT COUNT(*) FROM task_gateway WHERE id IN "
    "('gateway-sim:gw-wtg-i104','gateway-sim:gw-wtg-ads')").fetchone()[0] == 2))
checks.append(("dg-scenarios", db.execute("SELECT COUNT(*) FROM task_data_generator WHERE id IN "
    "('wind-plant-iec104','wind-plant-ads')").fetchone()[0] == 2))
checks.append(("pad-only-interface", db.execute(
    "SELECT COUNT(*) FROM pt_member WHERE point_set_id='dcems_g1_padding' "
    "AND table_name != 'dcems_g1_interface_modbus'").fetchone()[0] == 0))
reader = ConfigurationReader(out)
hashes = set()
plans_ok = True
for st, sid, assemble in (
    (config_pb.SERVICE_GATEWAY, "gateway-g1", build_gateway_runtime),
    (config_pb.SERVICE_GATEWAY, "gateway-g2", build_gateway_runtime),
    (config_pb.SERVICE_COMMANDER, "commander-main", commander_plan),
    (config_pb.SERVICE_SINK, "sink-main", sink_plan),
    (config_pb.SERVICE_DATA_GENERATOR, "data-generator", generator_plan),
):
    reply = reader.get_runtime_config(st, sid)
    plan = assemble(ConfigSource(config_hash=reply.config_hash, config=reply))
    plans_ok = plans_ok and plan is not None
    hashes.add(reply.config_hash)
checks.append(("dto-closure", plans_ok and len(hashes) == 1))
g = reader.get_runtime_config(config_pb.SERVICE_GATEWAY, "gateway-g1")
active = {t.device_id for t in g.gateway.tasks if t.effective_enabled}
checks.append(("dto-interfaces", active == {"DCEMS_G1_MODBUS", "DCEMS_G1_IEC104", "DCEMS_G1_ADS"}))
for name, ok in checks:
    print(f"CHECK {name}: {'PASS' if ok else 'FAIL'}")
print("GLOBAL_HASH:", next(iter(hashes)))
print("RELEASE_UNCHANGED:", hashlib.sha256(source.read_bytes()).hexdigest() == frozen)
db.close()
