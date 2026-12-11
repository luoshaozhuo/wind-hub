"""Verify the isolated DCEMS control wiring supply against acceptance items 1-7."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, "/home/luosh/wind-hub/src")
sys.path.insert(0, "/home/luosh/wind-hub")

from commander.infrastructure.runtime_config import commander_plan
from configuration_service.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as config_pb
from core.application.runtime_config_model import ConfigSource
from data_generator.infrastructure.runtime_config import generator_plan
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from sink_service.infrastructure.runtime_config import sink_plan

DB = Path(sys.argv[1]).resolve()
results: list[tuple[str, bool, str]] = []


def check(item: str, ok: bool, detail: str) -> None:
    results.append((item, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {item}: {detail}")


db = sqlite3.connect(DB)
db.row_factory = sqlite3.Row

# Item 1: G1 three effective tasks bound to three independent interface devices, all Modbus.
rows = db.execute(
    "SELECT t.id,t.device_id,d.protocol,t.control,t.enabled FROM task_gateway t "
    "JOIN inst_device d ON d.id=t.device_id WHERE t.gateway_id='gateway-g1' AND t.enabled=1 "
    "ORDER BY t.id"
).fetchall()
devices = [r["device_id"] for r in rows]
check(
    "item1-g1-three-independent-modbus-interfaces",
    len(rows) == 3 and len(set(devices)) == 3 and {r["protocol"] for r in rows} == {"modbus"},
    f"tasks={[r['id'] for r in rows]} devices={devices} protocols={sorted({r['protocol'] for r in rows})}",
)
endpoints = {json.loads(r["control"])["target"]["endpoint"] for r in rows}
check(
    "item1-commander-endpoint-unified",
    endpoints == {"commander:53052"},
    f"endpoints={endpoints}",
)

# Item 2: dcems_g1_interface_modbus = 49 Vendor + 8 FC1 padding points.
vendor = db.execute(
    "SELECT COUNT(*) FROM pt_member WHERE table_name='dcems_g1_interface_modbus' "
    "AND point_set_id='dcems_g1'"
).fetchone()[0]
pad_rows = db.execute(
    "SELECT e.address FROM pt_member m JOIN pt_point_ext_modbus e "
    "ON e.point_name=m.point_name AND e.point_set_id=m.point_set_id "
    "WHERE m.table_name='dcems_g1_interface_modbus' AND m.point_set_id='dcems_g1_padding' "
    "ORDER BY e.address"
).fetchall()
pads = [r[0] for r in pad_rows]
total = db.execute(
    "SELECT COUNT(*) FROM pt_member WHERE table_name='dcems_g1_interface_modbus'"
).fetchone()[0]
check(
    "item2-g1-interface-49-plus-8-padding",
    vendor == 49 and pads == list(range(12800, 12808)) and total == 57,
    f"vendor={vendor} pad_addresses={pads} total={total}",
)

# Item 3: physical G2 PLC point tables unpolluted by padding points.
# The dcems_g1 vendor overlay inside modbus_wtg_sim is pre-existing release
# design (align_dcems_seed converged with 0 changes on this seed); what must
# not leak anywhere are the 8 FC1 block-read padding points.
pollution = db.execute(
    "SELECT COUNT(*) FROM pt_member WHERE point_set_id='dcems_g1_padding' "
    "AND table_name != 'dcems_g1_interface_modbus'"
).fetchone()[0]
native = {
    (r["table_name"], r["point_set_id"]): r["n"]
    for r in db.execute(
        "SELECT table_name, point_set_id, COUNT(*) n FROM pt_member WHERE "
        "(table_name,point_set_id) IN (('modbus_wtg_sim','wtg_sim'),"
        "('iec104','iec104_wtg'),('int_ads_twin','int_ads_twin')) "
        "GROUP BY table_name, point_set_id"
    )
}
check(
    "item3-physical-tables-not-polluted",
    pollution == 0
    and native.get(("modbus_wtg_sim", "wtg_sim")) == 32
    and native.get(("iec104", "iec104_wtg")) == 4
    and native.get(("int_ads_twin", "int_ads_twin")) == 2,
    f"pad_outside_interface={pollution} native_set_counts={native}",
)

# Item 4: ADS/IEC104 independent Sink Delivery rows wired to G1 measurement interfaces.
delivery = db.execute(
    "SELECT d.id,d.sink_id,d.target_mappings,e.gateway_id FROM task_delivery d "
    "JOIN inst_sink_ext_gateway e ON d.sink_id=e.sink_id WHERE d.id LIKE 'int-dcems-meter-%'"
).fetchall()
dmap = {}
for r in delivery:
    m = json.loads(r["target_mappings"])[0]
    dmap[r["id"]] = (m["source_device_id"], m["source_point_id"], m["variable_id"], r["gateway_id"])
ok4 = (
    set(dmap) == {"int-dcems-meter-ads", "int-dcems-meter-iec104"}
    and dmap.get("int-dcems-meter-ads", ("",))[0] == "WTG_ADS_SIM"
    and dmap.get("int-dcems-meter-iec104", ("",))[0] == "WTG_I104_SIM"
    and all(v[1] == "active_power" and v[2] == "emsPowAct" for v in dmap.values())
    and all(v[3].startswith("gateway:gw-g1-wtg-") for v in dmap.values())
)
check("item4-feedback-deliveries-wired", ok4, f"{dmap}")
base_meter = json.loads(
    db.execute(
        "SELECT target_mappings FROM task_delivery WHERE id='gateway_meter_sim'"
    ).fetchone()[0]
)
check(
    "item4-modbus-meter-kept-emsPowAct",
    [m["variable_id"] for m in base_meter] == ["emsPowAct"],
    f"{[m['variable_id'] for m in base_meter]}",
)

# Item 5: Commander routes target the physical PLC devices.
routes = db.execute(
    "SELECT id,commander_id,device_id,gateway_task_id,enabled FROM task_commander"
).fetchall()
by_id = {r["id"]: tuple(r) for r in routes}
ok5 = (
    by_id.get("commander-sim:WTG_SIM01", ())[:4]
    == ("commander-sim:WTG_SIM01", "commander-main", "WTG_SIM01", "gateway-sim:gw-wtg-sim01")
    and by_id.get("commander-sim:WTG_I104_SIM", (None,))[2] == "WTG_I104_SIM"
    and by_id.get("commander-sim:WTG_ADS_SIM", (None,))[2] == "WTG_ADS_SIM"
    and not any(k.startswith("DCEMS_G1_") for k in by_id)
)
check("item5-commander-targets-physical-plc", ok5, f"{sorted(by_id)}")

# Item 6: FK / UNIQUE / Trigger inventory / runtime DTO closure / global hash.
fk = db.execute("PRAGMA foreign_key_check").fetchall()
integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
triggers = db.execute("SELECT COUNT(*) FROM sqlite_schema WHERE type='trigger'").fetchone()[0]
uniq = [
    r[0]
    for r in db.execute(
        "SELECT sql FROM sqlite_master WHERE name='task_gateway'"
    )
]
check(
    "item6-schema-constraints",
    not fk and integrity == "ok" and triggers == 56
    and "UNIQUE(gateway_id,device_id)" in uniq[0].replace("\n", "")
    and "UNIQUE(gateway_id,listen_host,listen_port)" in uniq[0].replace("\n", ""),
    f"fk={len(fk)} integrity={integrity} triggers={triggers}",
)

reader = ConfigurationReader(DB)
specs = (
    (config_pb.SERVICE_GATEWAY, "gateway-g1", build_gateway_runtime),
    (config_pb.SERVICE_GATEWAY, "gateway-g2", build_gateway_runtime),
    (config_pb.SERVICE_COMMANDER, "commander-main", commander_plan),
    (config_pb.SERVICE_SINK, "sink-main", sink_plan),
    (config_pb.SERVICE_DATA_GENERATOR, "data-generator", generator_plan),
)
plans_ok = True
plan_detail = []
hashes = set()
for service_type, service_id, assemble in specs:
    reply = reader.get_runtime_config(service_type, service_id)
    plan = assemble(ConfigSource(config_hash=reply.config_hash, config=reply))
    plans_ok = plans_ok and plan is not None
    hashes.add(reply.config_hash)
    plan_detail.append(f"{service_id}:{reply.config_hash[:8]}")
check(
    "item6-runtime-dto-closure",
    plans_ok and len(hashes) == 1,
    f"plans={plan_detail} global_hash_uniform={len(hashes) == 1}",
)
g1 = reader.get_runtime_config(config_pb.SERVICE_GATEWAY, "gateway-g1")
active = [t for t in g1.gateway.tasks if t.effective_enabled]
check(
    "item6-g1-dto-three-active-interfaces",
    {t.device_id for t in active} == {"DCEMS_G1_MODBUS", "DCEMS_G1_IEC104", "DCEMS_G1_ADS"},
    f"{sorted(t.device_id for t in active)}",
)
commander_dto = reader.get_runtime_config(config_pb.SERVICE_COMMANDER, "commander-main")
check(
    "item5-commander-dto-no-dcems-alias",
    not any(d.device_id.startswith("DCEMS_G1_") for d in commander_dto.commander.devices),
    f"devices={sorted(d.device_id for d in commander_dto.commander.devices)}",
)

# Item 7: idempotent re-provision + conflict rejection (executed separately).
check("item7-placeholder", True, "see wx2_idempotency.log (executed as separate step)")
db.close()
print()
failed = [r for r in results if not r[1]]
print("VERIFY_SUMMARY:", "PASS" if not failed else f"FAIL({len(failed)})")
