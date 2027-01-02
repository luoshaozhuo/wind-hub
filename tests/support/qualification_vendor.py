"""从已许可的独占 DCEMS 演练部署生成当次参与者和数据绑定，不获取现场设备凭据。"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from tests.support.functional_preflight import check_vendor_mount
from tests.support.functional_vendor import inspect, verify
from tests.support.qualification_stack import docker

PROFILES = {
    "capacity",
    "soak",
    "control",
    "dcems_control",
    "three_exit",
    "scenario_matrix",
    "business_fault",
    "full_chain_fault",
    "control_matrix",
    "control_safety",
}
CONTROL = {"control", "dcems_control", "control_matrix", "control_safety"}


def project_scope(suite: str, profile: str) -> tuple[str, str]:
    """不同目录的厂商实例须使用独占控制网和地址段。"""
    if suite == "int":
        return "", "192.168.51"
    if profile in {"capacity", "soak"}:
        return "FLEET_", "192.168.52"
    if profile == "control_matrix":
        return "CONTROL_MATRIX_", "192.168.53"
    return "", "192.168.54"


def vendor_project(suite: str, profile: str) -> str:
    prefix = f"WIND_HUB_{suite.upper()}_"
    scope, _ = project_scope(suite, profile)
    key = prefix + scope + "VENDOR_PROJECT"
    project = os.environ.get(key, "")
    if not re.fullmatch("windhub-" + suite + "-vendor-[a-z0-9]{12,40}", project):
        pytest.fail(f"BLOCKED: {profile} needs isolated {key}", pytrace=False)
    keys = ["DCEMS_DB_USER", "DCEMS_DB_PASSWORD", "DCEMS_DATABASE", "DCEMS_SQL"]
    if profile in CONTROL:
        keys += ["DCEMS_WEB_USER", "DCEMS_WEB_PASSWORD", scope + "DCEMS_URL"]
    section = {
        "scenario_matrix": "SCENARIOS",
        "control_matrix": "CONTROL_CASES",
        "control_safety": "CONTROL_SAFETY",
    }.get(profile)
    if section:
        keys.append(section)
    missing = [prefix + k for k in keys if not os.environ.get(prefix + k)]
    if missing:
        pytest.fail("BLOCKED: missing " + ", ".join(missing), pytrace=False)
    query = os.environ[prefix + "DCEMS_SQL"]
    if "{device}" not in query or not query.strip().upper().startswith("SELECT "):
        pytest.fail("BLOCKED: invalid " + prefix + "DCEMS_SQL", pytrace=False)
    return project


def vendor_resources(project: str, world: Path, prefix: str, profile: str) -> dict[str, Any]:
    """在连接 G1 之前检查官方服务的实际挂载、网络成员和回环端口。"""

    def owned(role: str) -> dict[str, Any]:
        identity = docker(
            "ps",
            "--no-trunc",
            "-q",
            "--filter",
            "label=com.docker.compose.project=" + project,
            "--filter",
            "label=com.docker.compose.service=" + role,
        )
        obj = inspect("container", identity)
        assert obj["State"]["Running"] and not obj["HostConfig"]["Privileged"]
        return obj

    server = owned("dc-ems-server")
    db = owned("dc-ems-db")
    networks = server["NetworkSettings"]["Networks"]
    plant = project + "_plant_control"
    assert set(networks) == {plant, project + "_default"}
    network = inspect("network", networks[plant]["NetworkID"])
    assert network["Name"] == plant
    assert network["Internal"] and set(network["Containers"]) == {server["Id"]}
    assert set(db["NetworkSettings"]["Networks"]) == {project + "_default"}
    private = inspect("network", networks[project + "_default"]["NetworkID"])
    assert set(private["Containers"]) == {server["Id"], db["Id"]}
    (mount,) = [m for m in server["Mounts"] if m["Destination"] == "/opt/dc-ems/data.json"]
    assert mount["Type"] == "bind" and not mount["RW"]
    if profile in {"capacity", "soak"}:
        if json.loads(Path(mount["Source"]).read_bytes()) != json.loads(
            (world / "data.json").read_bytes()
        ):
            raise ValueError("DCEMS capacity catalog mismatch")
    else:
        check_vendor_mount(world, Path(mount["Source"]), matrix=profile == "control_matrix")
    ports = [p for group in server["NetworkSettings"]["Ports"].values() for p in group or []]
    assert ports and all(p["HostIp"] in {"127.0.0.1", "::1"} for p in ports)
    url_env = prefix + ("CONTROL_MATRIX_" if profile == "control_matrix" else "") + "DCEMS_URL"
    if profile in CONTROL:
        url = urlsplit(os.environ[url_env])
        assert url.hostname in {"localhost", "127.0.0.1"} and url.scheme in {"http", "https"}
        assert str(url.port or (443 if url.scheme == "https" else 80)) in {
            p["HostPort"] for p in ports
        }
    return {
        "server_container": server["Id"],
        "db_container": db["Id"],
        "image_id": server["Image"],
        "compose_project": project,
        "plant_id": network["Id"],
        "plant_ip": networks[plant]["IPAddress"],
        "database": os.environ[prefix + "DCEMS_DATABASE"],
        "user_env": prefix + "DCEMS_DB_USER",
        "db_password_env": prefix + "DCEMS_DB_PASSWORD",
        "username_env": prefix + "DCEMS_WEB_USER",
        "password_env": prefix + "DCEMS_WEB_PASSWORD",
        "url_env": url_env,
    }


def capacity_drain_seconds(count: int) -> int:
    """按冻结容量工况给出排空预算。"""
    return 180 if count == 100 else 120


def bind(
    world: Path,
    data: dict[str, Any],
    entries: dict[str, Any],
    vendor: dict[str, Any],
    prefix: str,
    profile: str,
) -> None:
    """只接受已核验的模拟映射。SQL 必须取自本轮实库，返回 W 和带时区的采样时间。"""
    verify(
        inspect("container", vendor["server_container"]),
        inspect("container", entries["gateway_g1"]["container"]),
        inspect("network", vendor["plant_id"]),
        vendor["compose_project"],
        scoped=True,
    )
    query = os.environ[prefix + "DCEMS_SQL"]
    if "{device}" not in query or not query.strip().upper().startswith("SELECT "):
        raise ValueError("DCEMS_SQL must identify the observed device")
    fleet = profile in {"capacity", "soak"}
    if fleet:
        targets = [
            {
                "simulated_device": "WTG_CAP001",
                "gateway_device": "WTG_SIM01",
                "vendor_device": "d10001",
            }
        ]
    else:
        targets = json.loads((world / "dcems-scope.json").read_bytes())["targets"]
    with closing(sqlite3.connect(f"file:{world}/configuration.sqlite3?mode=ro", uri=True)) as db:
        task_ids = dict(
            db.execute(
                "SELECT device_id,id FROM task_gateway WHERE gateway_id='gateway-g1' AND enabled=1"
            )
        )
    variants = (
        data["segments"]["XMOD-TC-001-01"]["protocols"]
        if profile == "control"
        else {"modbus": data}
    )
    for item in variants.values():
        (target,) = [t for t in targets if t["simulated_device"] == item["source_device_id"]]
        device = target["vendor_device"]
        assert device in {"d10001", "d10002", "d10003"}
        sql = query.replace("{device}", device)
        item["dcems"] = dict(
            vendor,
            device_id=device,
            source_device_id=item["source_device_id"],
            source_point_id=item["source_point_id"],
            measurement_point_id="emsPowAct",
            sql=sql,
            feedback_sql=sql,
            feedback_point="emsPowAct",
            feedback_sql_unit="W",
            command_value_kw=450,
            control_point="ctrlActPow",
        )
        item["gateway_g1"] = dict(
            entries["gateway_g1"], gateway_id=task_ids[target["gateway_device"]]
        )
        # 容量和长稳只测数据出口，不部署控制写入服务。
        if not fleet:
            item["commander"] = dict(
                entries["commander"], gateway_query_token_env=prefix + "COMMANDER_GATEWAY_TOKEN"
            )
    if profile == "control":
        entries["dcems"] = {
            "container": vendor["server_container"],
            "image_id": vendor["image_id"],
            "project": vendor["compose_project"],
        }
        data["segments"] = {"XMOD-TC-004-01": {"protocols": variants}}
    else:
        data["vendor_image_id"] = vendor["image_id"]
        data["recovery"] = {
            "fault_hold_seconds": 7,
            "min_source_persisted_fraction": dict.fromkeys(
                ("kafka", "nats", "redis", "tdengine"), 1.0
            ),
        }
        if fleet:
            name = prefix + "FLEET_LIMITS"
            limits = json.loads(Path(os.environ[name]).read_bytes()) if os.environ.get(name) else {}
            count = int(data["generator"]["scenario_id"].split("-")[-1])
            settings: dict[str, Any] = {
                "device_count": count,
                "point_count_per_device": 500,
                "sample_hz": 10,
                "scenario_id": data["generator"]["scenario_id"],
                "duration_s": 600 if profile == "soak" else 60,
                "drain_timeout_s": capacity_drain_seconds(count),
                "resource_bounds": limits.get(profile, {}).get(str(count), {}),
                "min_persisted_fraction": 0.99,
            }
            if profile == "soak":
                settings.update(
                    observe_interval_s=30,
                    monitored_services=["collector", "sink", "storage", "gateway_g2"],
                    min_persisted_fraction=limits.get("min_persisted_fraction"),
                    max_partition_lag=limits.get("max_partition_lag"),
                )
                data["soak"] = settings
            else:
                data["capacity"] = {str(count): settings}
        section = {
            "scenario_matrix": "scenarios",
            "control_matrix": "control_cases",
            "control_safety": "control_safety",
        }.get(profile)
        if section:
            location = os.environ.get(prefix + section.upper())
            if not location:
                pytest.fail(
                    "BLOCKED: missing selected stimuli " + prefix + section.upper(), pytrace=False
                )
            data[section] = json.loads(Path(location).read_bytes())
            if profile == "control_safety":
                # 厂商启动时验证许可，数据库仅证明唯一非空配置，禁止输出许可内容。
                data[section]["CTRL-10"] = {
                    "license_sql": (
                        "SELECT count(*) = 1 AND count(NULLIF(btrim(val), '')) = 1 "
                        "FROM ems_config WHERE var_path = 'license'"
                    ),
                    "expected_license_state": "t",
                }
