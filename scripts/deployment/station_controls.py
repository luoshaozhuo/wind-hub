"""只读核对十机仿真场景，生成逐项请求样本。无网络发送功能。"""

import json
from pathlib import Path
from typing import Any

MODES = (
    "emsActPowerEnable",
    "emsReactPowerEnable",
    "bFreCtrlEnableFlag",
    "actInertiaModeEnable",
    "freReactModEnable",
)


def request(name: str, enabled: bool) -> dict[str, dict[str, bool]]:
    """仅接受约定的控制类型与 JSON 布尔值。"""
    if name not in MODES or type(enabled) is not bool:
        raise ValueError("不支持的控制类型或参数值")
    return {"param": {"fc_" + name: enabled}}


def check_body(body: object) -> str:
    """对照本次仿真使用的单项配置请求，拒绝同批切换和错误作用域。"""
    if isinstance(body, dict):
        for name in MODES:
            for state in (True, False):
                if body == request(name, state) and body["param"]["fc_" + name] is state:
                    return name
    raise ValueError("请求须与单项 fc_ 配置模板一致")


def check_seed(seed: dict[str, Any]) -> None:
    """核对仿真场景所需的基础配置、作用域和地址集，不代表实际运行状态。"""
    settings = {r["varPath"]: r for r in seed["emsConfig"]}
    for name in MODES:
        item = settings[name]
        if item["dataType"] != "B" or any(
            str(item[k]).lower() != "false" for k in ("val", "initVal")
        ):
            raise ValueError("启动应保持退出 " + name)
    for name, val in {"dispatchTypeAct": "1", "dispatchTypeReAct": "1", "iWTUnits": "10"}.items():
        if str(settings[name]["val"]) != val:
            raise ValueError(name)
    devices = seed["devices"]
    if len(devices) != 11 or len(seed["edgeServers"]) != 11:
        raise ValueError("场站设备或服务数不符")
    for i, (device, server) in enumerate(zip(devices, seed["edgeServers"], strict=True)):
        identity = f"d{10000+i}" if i else "fp"
        if (device["deviceId"], device["serverId"], device["addrSet"], server["port1"]) != (
            identity,
            i + 1,
            1 if i else 2,
            15020 + i,
        ):
            raise ValueError(identity)
        if i and (device["forbidenAct"] or device["forbidenReactAct"]):
            raise ValueError("风机被禁控 " + identity)
    points = seed["edgeaddrset"]
    remote = {r["varPath"] for r in points if r["setId"] == 1 and r["isCtrl"]}
    if not {"ctrlActPow", "ctrlReActPow"} <= remote:
        raise ValueError("双轴出口缺失")
    for group, total in ((1, 49), (2, 14)):
        rows = [r for r in points if r["setId"] == group]
        if (
            len(rows) != total
            or len({r["addr"] for r in rows}) != total
            or len({r["varPath"] for r in rows}) != total
        ):
            raise ValueError("地址集缺项或重复")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path, help="十机场景包的 data.json")
    parser.add_argument("--body", type=Path, help="仅含脱敏请求体的 JSON")
    args = parser.parse_args()
    check_seed(json.loads(args.seed.read_bytes()))
    if args.body:
        print(check_body(json.loads(args.body.read_bytes())))
    else:
        print(
            json.dumps(
                {
                    action: [request(n, state) for n in MODES]
                    for action, state in (("on", True), ("off", False))
                },
                indent=2,
            )
        )
