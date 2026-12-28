"""直接校验预览库和逐点摘要，隔离仿真授权后再检查实际启用状态。"""

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from configuration_service.infrastructure.persistence.view_snapshot import _row
from contracts.configuration_pb2 import DomainPolicy

root = Path(sys.argv[1])


def check(path, n, enabled):
    digests = []
    for name, width in [("dcems", 5), ("em", 2)]:
        d = path / "candidate" / name
        c = sqlite3.connect(f"file:{d}/configuration.sqlite3?mode=ro", uri=True)
        c.row_factory = sqlite3.Row
        policies = {
            a: DomainPolicy.FromString(b)
            for a, b in c.execute("select id,payload from serv_domain_policy")
        }
        binding = policies["simulation-readback"]
        b = binding.binding_spec
        assert binding.enabled == enabled and (b.consumer, b.purpose, b.access) == (
            "simulation-audit",
            "readback_audit",
            "read",
        )
        r = policies[b.resource_id].resource_spec
        assert (r.sink_id, r.key_prefix, r.db_index) == ("ems_redis", "windhub", 0)
        assert (
            c.execute(
                "select count(*) from task_delivery where id=? and sink_id=? "
                "and data_level='business' and delivery_mode='realtime' "
                "and enabled=1 and retired=0",
                (r.delivery_id, r.sink_id),
            ).fetchone()[0]
            == 1
        )
        report = json.loads((d / "manifest.json").read_text())["feedback"]
        rows = report["points"]
        assert report["enabled"] == enabled and len(rows) == len(binding.inputs) == n * width
        for i, row in enumerate(rows):
            dev = f"WTG_SIM{i//width+1:02d}"
            k = i % width
            point = (
                "readback_"
                + (
                    "active",
                    "reactive",
                    "inertia_target",
                    "inertia_mode",
                    "reactive_blocked",
                )[k]
            )
            role = (
                "feedback:"
                + (
                    "sim_active_power_setpoint__wtg_sim",
                    "sim_reactive_power_setpoint__wtg_sim",
                    "wtg_inertia_target",
                    "wtg_inertia_mode",
                    "wtg_reactive_blocked",
                )[k]
            )
            unit = ("watt", "var", "watt", "none", "none")[k]
            sig = policies[binding.inputs[i]]
            s = sig.signal_spec
            assert (
                sig.enabled,
                sig.object_id,
                s.device_id,
                s.role,
                s.point,
                s.unit,
                s.operator,
                s.max_skew_ms,
            ) == (enabled, dev, dev, role, point, unit, "direct", 1000)
            (t,) = c.execute(
                "select t.* from pt_table_view t join inst_device_view d "
                "on d.point_table_name=t.table_name and d.protocol=t.protocol "
                "where d.id=? and t.point_name=? and t.business_point_name=? "
                "and d.model_id='wtg_sim_physical' "
                "and d.enabled=1 and t.protocol='modbus'",
                (dev, point, point),
            )
            assert (
                t["register_type"],
                t["address"],
                t["unit"],
                t["scale"],
                t["offset"],
            ) == (
                "input",
                100 + 2 * k,
                unit,
                1,
                0,
            )
            assert (
                c.execute(
                    "select count(*) from task_commander where device_id=? and enabled=1",
                    (dev,),
                ).fetchone()[0]
                == 1
            )
            addr = _row([t[x] for x in ("register_type", "address", "count", "slave_id")])
            h = hashlib.sha256(
                _row(
                    [
                        "simulation",
                        "wtg_sim_physical",
                        dev,
                        "modbus_wtg_sim",
                        point,
                        addr,
                        "read",
                        None,
                        t["dtype"],
                        unit,
                        _row([t["scale"], t["offset"]]),
                        role,
                        "binding",
                    ]
                )
            ).hexdigest()
            assert row == {
                "device": dev,
                "role": role,
                "max_skew_ms": 1000,
                "input_register": 100 + 2 * k,
                "model": "wtg_sim_physical",
                "table": "modbus_wtg_sim",
                "point": point,
                "direction": "read",
                "unit": unit,
                "purpose": "binding",
                "digest": h,
            }
            assert (
                (
                    s.approved_digest == h
                    and s.reviewer_id == "simulation-uid-" + str(os.getuid())
                    and s.reviewed_ms > 0
                )
                if enabled
                else not s.approved_digest
            )
        digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
        assert digest == report["digest"]
        print(path.name, name, len(rows), enabled, digest, flush=True)
        digests.append(digest)
        c.close()
    return digests


for label, n, modes in [("s3", 3, []), ("s10", 10, [])]:
    args = ["--count", str(n), "--simulate-remote"] + (["--internal"] + modes if modes else [])
    base = [sys.executable, "-m", "scripts.deployment.station_bundle"]
    p = root / label
    if not p.exists():
        subprocess.run(base + [str(p)] + args, check=True)
    hashes = check(p, n, False)
    dst = root / (label + "-reviewed")
    if not dst.exists():
        subprocess.run(base + [str(dst)] + args + ["--review-feedback", *hashes], check=True)
    assert hashes == check(dst, n, True)
