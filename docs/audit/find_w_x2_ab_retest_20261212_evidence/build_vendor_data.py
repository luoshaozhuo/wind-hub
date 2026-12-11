"""Build a TEST-OWNED DCEMS device template (3 turbines) — vendor original untouched.

The vendor deploy contract explicitly supports isolated device-template override
via DEPLOY_DATA_JSON (deploy.sh prepare_compose_env). Per the vendor README,
adding turbines = copying device instances + adding edgeServers entries while
the 49-var edgeaddrset/turbPoint/emsPoint sets stay fixed.
"""
from __future__ import annotations

import json
from pathlib import Path

src = json.load(open("/home/luosh/wind-hub/third_party/dc-ems/app/server/data.json"))
out = Path("/tmp/wx2-rc01/dcems-data-3turb.json")

devices = []
servers = [
    {"id": None, "serverName": "PLC1", "serverIp1": "gateway-g1", "port1": 15021,
     "serverIp2": None, "port2": None, "interval": 500, "serverType": "MODBUSTCP", "protocolInfo": None},
    {"id": None, "serverName": "PLC2", "serverIp1": "gateway-g1", "port1": 15022,
     "serverIp2": None, "port2": None, "interval": 500, "serverType": "MODBUSTCP", "protocolInfo": None},
    {"id": None, "serverName": "PLC3", "serverIp1": "gateway-g1", "port1": 15023,
     "serverIp2": None, "port2": None, "interval": 500, "serverType": "MODBUSTCP", "protocolInfo": None},
]
for i, dev_id in enumerate(("d10001", "d10002", "d10003"), start=1):
    d = json.loads(json.dumps(src["devices"][0]))
    d["deviceId"] = dev_id
    d["deviceName"] = dev_id
    d["serverId"] = i
    d["lineNo"] = i
    d["addrSet"] = 1  # shared fixed 49-var register layout per README
    devices.append(d)

tpl = json.loads(json.dumps(src))
tpl["devices"] = devices
tpl["edgeServers"] = servers
out.write_text(json.dumps(tpl, ensure_ascii=False))
print("DATA_JSON_WRITTEN", out)
print("devices:", [(d["deviceId"], d["serverId"]) for d in devices])
print("servers:", [(s["serverName"], s["serverIp1"], s["port1"]) for s in servers])
print("edgeaddrset kept:", len(tpl["edgeaddrset"]), "turbPoint kept:", len(tpl["turbPoint"]), "emsPoint kept:", len(tpl["emsPoint"]))
