"""只读核对部署基线并生成场站接线草案。禁止直接作为投运配置。"""

from __future__ import annotations

import argparse
import json
import sqlite3
from contextlib import closing
from ipaddress import IPv4Address
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
# 原始模板的 isCtrl 仅表示可建立写定位器。授权取决于实际命令链。
POWER_WRITES = frozenset({"ctrlActPow", "ctrlReActPow"})
REMOTE_WRITES = frozenset(
    {
        "ctrlStart",
        "ctrlStop",
        "emsActPowerSetInertia",
        "emsActCtrlMode",
        "emsReactPowerSetStatusWrite",
    }
)
_TYPES = {"I": "int32", "B": "bool", "F": "float32"}
_AREAS = {"4": "holding", "1": "discrete_input", "0": "coil"}


def _check(db: sqlite3.Connection, points: list[dict[str, Any]]) -> None:
    """按集合核对完整区间和只读边界，逐行对照原始风机映射。"""
    if (
        db.execute("pragma integrity_check").fetchall() != [("ok",)]
        or db.execute("pragma foreign_key_check").fetchone()
    ):
        raise ValueError("inconsistent seed")
    actual = set(
        db.execute("""SELECT p.name,p.raw_dtype,m.register_type,m.address,m.count,m.slave_id
    FROM pt_point p JOIN pt_point_ext_modbus m ON p.name=m.point_name AND p.set_id=m.point_set_id
    WHERE p.set_id='dcems_g1'""")
    )
    seen: set[tuple[int, str, int]] = set()
    names: set[tuple[int, str]] = set()
    for row in points:
        e = row["edge"]
        s = e["setId"]
        slave, area, raw = e["addr"].split(".")
        addr = int(raw)
        dtype = _TYPES[e["dataType"]]
        size = 1 if dtype == "bool" else 2
        if (
            row["width"] != size
            or row["dtype"] != dtype
            or row["word_order"] != ("big_endian" if size == 2 else None)
            or row["direction"]
            != ("command" if e["varPath"] in POWER_WRITES | REMOTE_WRITES else "read")
            or (row["direction"] == "command" and not e["isCtrl"])
        ):
            raise ValueError("conflicting catalog metadata")
        if e["varPath"] == "freReactDst" and (
            s != 2
            or row["unit"] != "kvar"
            or row["g2"]["unit"] != "kvar"
            or row["g2"]["point"] != "pvr_reactive_target"
            or e["coe"] not in (None, 1)
            or e["plus"] not in (None, 0)
            or dtype != "float32"
        ):
            raise ValueError("invalid PVR reactive target")
        key = (s, e["varPath"])
        if key in names or s not in (1, 2) or slave != "1" or not 0 <= addr <= 65536 - size:
            raise ValueError("invalid Modbus identity or range")
        names.add(key)
        if (area in ("0", "1")) != (dtype == "bool") or e["highBit"] != int(dtype == "bool"):
            raise ValueError("unexpected type or byte order")
        if s == 2 and (e["isCtrl"] or area == "0"):
            raise ValueError("station point cannot be a command outlet")
        for j in range(size):
            address = (s, area, addr + j)
            if address in seen:
                raise ValueError("overlapping registers")
            seen.add(address)
        if s == 1:
            expected = (key[1], dtype, _AREAS[area], addr, size, 1)
            if expected not in actual:
                raise ValueError("G1 DB mismatch: " + key[1])
            actual.remove(expected)
    if actual or sum(s == 1 for s, _ in names) != 49 or len(names) != 63:
        raise ValueError("unexpected point sets")


def plan(slots: dict[int, str], root: Path = _ROOT) -> dict[str, Any]:
    """固定设备槽号，避免因删除中间一台设备而改变其他风机身份。"""
    if not slots or any(type(i) is not int or not 1 <= i <= 9999 for i in slots):
        raise ValueError("invalid turbine slot")
    ips = [IPv4Address(v) for v in slots.values()]
    if len(set(ips)) != len(ips) or any(
        int(ip) >> 24 == 0
        or ip.is_multicast
        or ip.is_unspecified
        or ip.is_loopback
        or ip.is_reserved
        for ip in ips
    ):
        raise ValueError("invalid or duplicate turbine address")
    return wiring(slots, root)


def wiring(
    slots: dict[int, str] | range, root: Path, *, simulate_remote: bool = False
) -> dict[str, Any]:
    """设备编号和 G1 地址由槽号确定，独立调试配置不需要现场 IP。"""
    catalog = json.loads(
        Path(__file__).with_name("station_points.json").read_text(encoding="utf-8")
    )
    points = catalog["points"]
    codes = [r["code"] for r in points + catalog["station_only"]]
    if len(codes) != len(set(codes)):
        raise ValueError("duplicate signal code")
    seed = json.loads(
        (root / "third_party/dc-ems/app/server/data.json").read_text(encoding="utf-8")
    )
    if seed["syncdata"] or any(
        x["groupName"] == "sync" and x["itemName"] == "redisCon" for x in seed["sysconfig"]
    ):
        raise ValueError("parallel Redis input")
    if seed["edgeaddrset"] != [r["edge"] for r in points if r["edge"]["setId"] == 1]:
        raise ValueError("vendor turbine mapping changed")
    uri = (root / "deploy/windhub_configuration.sqlite3").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        _check(db, points)
    writable = POWER_WRITES | REMOTE_WRITES if simulate_remote else POWER_WRITES
    servers = []
    devices = []
    routes = []
    for index, slot in enumerate([0, *sorted(slots)], 1):
        name = f"d{10000 + slot}" if slot else "fp"
        port = 15020 + slot
        servers.append(
            {
                "id": None,
                "serverName": name,
                "serverIp1": "gateway-g1",
                "port1": port,
                "serverIp2": None,
                "port2": None,
                "interval": 500,
                "serverType": "MODBUSTCP",
                "protocolInfo": None,
            }
        )
        devices.append(
            {
                "id": None,
                "deviceName": name,
                "deviceId": name,
                "serverId": index,
                "addrSet": 1 if slot else 2,
                "deviceType": "0" if slot else "3",
            }
        )
        routes.append(
            {
                "device": name,
                "collector_ip": slots.get(slot) if isinstance(slots, dict) else None,
                "g1_port": port,
                "commands_enabled": False,
            }
        )
    return {
        "production_ready": False,
        "scope": "offline wiring only; empty database numbering; station type 3 unverified",
        "routes": routes,
        "vendor_fragment": {
            "edgeServers": servers,
            "devices": devices,
            "edgeaddrset": [
                {
                    **r["edge"],
                    "varPath": r.get("server_field", r["edge"]["varPath"]),
                    "isCtrl": r["edge"]["varPath"] in writable,
                    **(
                        {
                            "pointName": {
                                "ctrlReset": "复位保留位",
                                "emsActPowerChangeRate": "有功变化速度",
                            }[r["edge"]["varPath"]]
                        }
                        if r["edge"]["varPath"] in {"ctrlReset", "emsActPowerChangeRate"}
                        else {}
                    ),
                }
                for r in points
            ],
        },
        "station_only": catalog["station_only"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("turbines", nargs="+", metavar="SLOT=IP")
    args = parser.parse_args()
    slots: dict[int, str] = {}
    for item in args.turbines:
        num, ip = item.split("=", 1)
        if int(num) in slots:
            parser.error("duplicate slot")
        slots[int(num)] = ip
    data = plan(slots)
    args.directory.mkdir(mode=0o700)
    with (args.directory / "wiring.json").open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
