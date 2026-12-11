"""Item 7: idempotent re-provision and conflict rejection on disposable copies."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

SRC = "/tmp/windhub-wx2-rc01/config.sqlite3"
DRAFT = "/tmp/windhub-wx2-rc01/int-draft-in.json"


def snapshot(path: str) -> dict[str, list[tuple]]:
    db = sqlite3.connect(path)
    out = {}
    for t in (
        "task_gateway",
        "task_commander",
        "task_delivery",
        "inst_device",
        "inst_dev_ext_modbus",
        "pt_member",
        "pt_point_ext_modbus",
        "inst_sink_ext_gateway",
    ):
        out[t] = sorted(tuple(r) for r in db.execute(f"SELECT * FROM {t}"))
    db.close()
    return out


before = snapshot(SRC)
out2 = "/tmp/windhub-wx2-rc01/int-draft-out2.json"
Path(out2).unlink(missing_ok=True)
r = subprocess.run(
    [
        sys.executable,
        "-m",
        "tests.cross_module.prepare_control_wiring",
        "--isolated-db",
        SRC,
        "--int-draft",
        DRAFT,
        "--output-draft",
        out2,
        "--generator-endpoint",
        "data-generator:50061",
        "--generator-token-env",
        "WIND_HUB_GATEWAY_GENERATOR_TOKEN",
    ],
    capture_output=True,
    text=True,
    cwd="/home/luosh/wind-hub",
)
print("idempotent re-run rc:", r.returncode)
print("  stdout:", r.stdout.strip())
if r.returncode != 0:
    print("  stderr:", r.stderr.strip()[-400:])
after = snapshot(SRC)
print("logical state unchanged:", before == after)
draft1 = json.loads(Path("/tmp/windhub-wx2-rc01/int-draft-out.json").read_text())
draft2 = json.loads(Path(out2).read_text())
print("draft rewrite identical:", draft1 == draft2)
print(
    "rewritten G1 ids:",
    {
        p: v["gateway_g1"]["gateway_id"]
        for p, v in draft2["segments"]["XMOD-TC-004-01"]["protocols"].items()
    },
)

# --- conflict rejection on a disposable copy ---
copy = "/tmp/windhub-wx2-rc01/config-conflict.sqlite3"
Path(copy).unlink(missing_ok=True)
shutil.copy2(SRC, copy)
db = sqlite3.connect(copy)
db.execute("PRAGMA foreign_keys=ON")
db.execute(
    "INSERT INTO task_gateway (id,gateway_id,device_id,listen_host,listen_port,"
    "control,enabled,description) VALUES ('conflict-probe','gateway-g1','WTG_SIM01',"
    "'192.168.50.10',15022,'{}',0,'conflict probe')"
)
db.commit()
db.close()
sys.path.insert(0, "/home/luosh/wind-hub")
from tests.cross_module.prepare_control_wiring import provision

db = sqlite3.connect(copy)
db.execute("PRAGMA foreign_keys=ON")
try:
    provision(
        db,
        generator_endpoint="data-generator:50061",
        generator_token_env="WIND_HUB_GATEWAY_GENERATOR_TOKEN",
        feedback_points={"iec104": "active_power", "ads": "active_power"},
    )
except ValueError as exc:
    print("conflict rejected:", exc)
else:
    print("conflict NOT rejected: FAIL")
db.close()
