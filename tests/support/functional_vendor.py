"""只读核查本轮 Docker 隔离场 A 的实际挂载与网络。不会生成许可或控制设备。"""

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from tests.support.functional_preflight import check_vendor_mount


def inspect(kind: str, identity: str) -> dict[str, Any]:
    if not re.fullmatch("[a-f0-9]{64}", identity):
        raise ValueError("full Docker ID required")
    (item,) = json.loads(subprocess.check_output(["docker", kind, "inspect", identity], timeout=15))
    if not isinstance(item, dict) or item.get("Id") != identity:
        raise ValueError("object identity changed")
    return item


def verify(
    server: dict[str, Any],
    gateway: dict[str, Any],
    network: dict[str, Any],
    project: str,
    *,
    scoped: bool = False,
) -> None:
    """对照事先记录的项目、网络以及双方容器身份，拒绝额外厂控网络成员。"""
    name = project + "_plant_control" if scoped else "plant_control"
    if (
        not project
        or network["Name"] != name
        or network["Internal"] is not True
        or set(network["Containers"]) != {server["Id"], gateway["Id"]}
    ):
        raise ValueError("unexpected plant network")
    for obj, role in ((server, "dc-ems-server"), (gateway, "gateway-g1")):
        labels = obj["Config"]["Labels"]
        plant = obj["NetworkSettings"]["Networks"][name]
        if (
            not obj["State"]["Running"]
            or obj["HostConfig"]["Privileged"]
            or labels["com.docker.compose.service"] != role
            or plant["NetworkID"] != network["Id"]
            or plant["EndpointID"] != network["Containers"][obj["Id"]]["EndpointID"]
            or role not in plant["Aliases"]
        ):
            raise ValueError("unexpected container or endpoint")
    if (
        server["Config"]["Labels"]["com.docker.compose.project"] != project
        or gateway["Config"]["Labels"]["windhub.test.plant-id"] != network["Id"]
        or set(server["NetworkSettings"]["Networks"]) != {name, project + "_default"}
    ):
        raise ValueError("unexpected deployment")
    (mount,) = [m for m in server["Mounts"] if m["Destination"] == "/opt/dc-ems/data.json"]
    if mount["Type"] != "bind" or mount["RW"] is not False:
        raise ValueError("invalid vendor mount")
    if not any(server["NetworkSettings"]["Ports"].values()):
        raise ValueError("missing local vendor port")
    for bindings in server["NetworkSettings"]["Ports"].values():
        if any(b["HostIp"] not in {"127.0.0.1", "::1"} for b in bindings or []):
            raise ValueError("non-local vendor port")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("project")
    parser.add_argument("server")
    parser.add_argument("gateway")
    parser.add_argument("network")
    args = parser.parse_args()
    server = inspect("container", args.server)
    gateway = inspect("container", args.gateway)
    network = inspect("network", args.network)
    verify(server, gateway, network, args.project)
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "mounted.json"
        subprocess.run(
            ["docker", "cp", args.server + ":/opt/dc-ems/data.json", str(path)],
            check=True,
            timeout=15,
        )
        if path.is_symlink() or not path.is_file():
            raise ValueError("invalid catalog")
        check_vendor_mount(args.root, path)
    print(
        json.dumps(
            {
                "server": args.server,
                "gateway": args.gateway,
                "network": args.network,
                "image": server["Image"],
                "mount_verified": True,
            }
        )
    )
