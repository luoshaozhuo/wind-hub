"""为真实集成用例创建本轮独占的 Compose 工程。只发布回环端口。"""

from __future__ import annotations

import asyncio
import base64
import gzip
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
import time
from collections.abc import Iterator
from contextlib import ExitStack, closing, contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any
from unittest.mock import patch

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import configuration_pb2_grpc as rpc
from tests.cross_module.build_candidate import build
from tests.support.functional_preflight import prepare as prepare_tasks
from tests.support.functional_worlds import prepare

ROOT = Path(__file__).resolve().parents[2]
INFRA = {"redis": 6379, "nats": 4222, "tdengine": 6041, "kafka": 9092}
SERVICES = {
    "configuration": ("configuration", 50051, "CONFIGURATION_ADMIN"),
    "generator": ("data-generator", 53061, "GENERATOR_CLI"),
    "gateway_g1": ("gateway-g1", 50073, "GATEWAY_CLI"),
    "gateway_g2": ("gateway-g2", 53073, "GATEWAY_CLI"),
    "commander": ("commander-main", 53052, "COMMANDER_CLI"),
    "energy_manager": ("energy-manager-main", 50061, "ENERGY_MANAGER_QUERY"),
    "collector": ("collector", 50054, "COLLECTOR_QUERY"),
    "sink": ("sink-main", 50053, "SINK_QUERY"),
    "storage": ("storage-main", 51110, "STORAGE_CLI"),
}
IMAGES = {
    "TDENGINE_IMAGE": "tdengine/tdengine:3.3.6.13",
    "NATS_IMAGE": "nats:2.10-alpine",
    "REDIS_IMAGE": "redis:7-alpine",
    "KAFKA_IMAGE": "apache/kafka:3.9.1",
}
candidate = lru_cache(maxsize=1)(build)


class SubnetOverlapError(RuntimeError):
    """仅本轮测试网段冲突可以改选其他私有地址。"""


def reserve_network(run: str, cleanup: ExitStack, key: str, prefix: str) -> tuple[str, str]:
    """先申请独占设备网，再按实际网段生成本轮配置。"""
    name = "windhub-" + run + "-" + key
    for _ in range(8):
        try:
            ident = docker(
                "network",
                "create",
                "--internal",
                "--label",
                "windhub.run=" + run,
                "--subnet",
                prefix + ".0/24",
                name,
            )
        except SubnetOverlapError:
            prefix = f"10.{secrets.randbelow(256)}.{secrets.randbelow(256)}"
            continue
        cleanup.callback(docker, "network", "rm", ident)
        return name, prefix
    raise SubnetOverlapError("无法分配独占设备网段")


def docker(*args: str, env: dict[str, str] | None = None) -> str:
    """不把含部署秘密的 Compose 输出带入 JUnit。"""
    result = subprocess.run(
        ["docker", *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300
    )
    if result.returncode:
        if args[:2] == ("network", "create") and "overlap" in result.stderr.lower():
            raise SubnetOverlapError("设备网段与已有网络冲突")
        raise RuntimeError(f"docker {args[0]} {args[-1]} failed ({result.returncode})")
    return result.stdout.strip()


def ensure_engine() -> None:
    """供给前独立识别不可用的容器引擎，不掩盖构建或运行失败。"""
    try:
        docker("info", "--format", "{{.ServerVersion}}")
        docker("compose", "version")
    except (OSError, subprocess.TimeoutExpired, RuntimeError):
        pytest.fail(
            "BLOCKED: Docker daemon or Compose unavailable for isolated stack", pytrace=False
        )


def preserve(recordings: Path, directory: Path) -> None:
    """仅封存本轮模型录制和内容摘要，不归档含认证信息的 Compose 文件。"""
    directory.mkdir(mode=0o700)
    incomplete = sorted(p.name for p in recordings.glob("*.pending"))
    hashes = {}
    for source in recordings.glob("*.jsonl"):
        if source.is_symlink() or not source.is_file():
            raise ValueError("unsafe recording")
        destination = directory / (source.name + ".gz")
        with source.open("rb") as original, gzip.open(destination, "xb") as archive:
            shutil.copyfileobj(original, archive)
        with destination.open("rb") as stream:
            hashes[destination.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    (directory / ("partial-digests.json" if incomplete else "digests.json")).write_text(
        json.dumps(hashes, indent=2)
    )
    if incomplete:
        for name in incomplete:
            marker = recordings / name
            if marker.is_symlink() or not marker.is_file():
                raise ValueError("unsafe pending marker")
            shutil.copyfile(marker, directory / name)
        (directory / "incomplete.json").write_text(json.dumps(incomplete))
        raise RuntimeError(f"incomplete service recordings: {incomplete}")


def environment(world: Path, run: str, image: str) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k in {"HOME", "PATH", "DOCKER_CONFIG", "XDG_RUNTIME_DIR"}
    }
    for line in (ROOT / "deploy/env.example").read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        if key.endswith(("_TOKEN", "_SECRET", "_KEY")):
            env[key] = secrets.token_hex(32)
        elif key.endswith(("_ID", "_IP")) and val:
            env[key] = val
    env.update(
        IMAGES,
        WINDHUB_IMAGE=image,
        AR45_RUN=run,
        AR45_DB=str(world / "configuration.sqlite3"),
        AR45_EM_ID="energy-manager-main",
        AR45_EM_ENDPOINT="energy-manager:50061",
        TDENGINE_PASSWORD="taosdata",
        WIND_HUB_TDENGINE_USER="root",
        KAFKA_CLUSTER_ID=secrets.token_urlsafe(16),
    )
    return env


def model(
    env: dict[str, str], recordings: Path, roles: set[str], *, observe: frozenset[str] = frozenset()
) -> dict[str, Any]:
    """展开生产编排，再仅选取本组服务。命名卷由各自的临时工程管理。"""
    if not observe <= {"gateway_g2", "collector"} & roles:
        raise ValueError("invalid observation role")
    config = json.loads(
        docker(
            "compose",
            "--env-file",
            "/dev/null",
            "-p",
            env["AR45_RUN"],
            "--profile",
            "*",
            "-f",
            "deploy/compose.yaml",
            "-f",
            "tests/support/functional.compose.yaml",
            "config",
            "--format",
            "json",
            env=env,
        )
    )
    services = {}
    for role in sorted(roles):
        name = "data-generator" if role == "generator" else role.replace("_", "-")
        spec = config["services"][name]
        for key in ("depends_on", "profiles", "container_name"):
            spec.pop(key, None)
        if role in {"generator", "commander"} or role in observe:
            spec["entrypoint"] = ["python", "/observe_runtime.py"]
            spec.setdefault("volumes", []).extend(
                [
                    {"type": "bind", "source": str(recordings), "target": "/observations"},
                    {
                        "type": "bind",
                        "source": str(Path(__file__).with_name("observe_runtime.py").resolve()),
                        "target": "/observe_runtime.py",
                        "read_only": True,
                    },
                ]
            )
        port = INFRA[role] if role in INFRA else SERVICES[role][1]
        if role != "kafka":
            spec["ports"] = [{"target": port, "host_ip": "127.0.0.1", "protocol": "tcp"}]
        services[role] = (name, spec)
    if "storage" in services:
        settings = services["storage"][1]["environment"]
        if settings.get("WIND_HUB_CONTROL_EM_ID") and not settings.get("WIND_HUB_CONTROL_FARM_ID"):
            raise ValueError("Storage 配置了 EM，缺少 WIND_HUB_CONTROL_FARM_ID")
    return services


def _storage_sources(conn: sqlite3.Connection) -> None:
    """补齐存储恢复场中已启用、但 EM 单机夹具未供数的三个仿真设备。"""
    query = "SELECT scenario,model_parameters FROM task_data_generator WHERE enabled=1"
    (current,) = conn.execute(query).fetchall()
    scenario, params = map(json.loads, current)
    seed = ROOT / "deploy/windhub_configuration.sqlite3"
    with closing(sqlite3.connect(f"{seed.as_uri()}?mode=ro", uri=True)) as source:
        (original,) = source.execute(query).fetchall()
    full, models = map(json.loads, original)
    missing = {"PV_SIM01", "BESS_SIM01", "PPC_SIM01"}
    for key in ("devices", "gateways"):
        rows = [row for row in full[key] if row["device_id"] in missing]
        if {row["device_id"] for row in rows} != missing or any(
            row["device_id"] in missing for row in scenario[key]
        ):
            raise ValueError("unexpected storage simulation topology")
        scenario[key].extend(rows)
    for device in scenario["devices"]:
        if device["device_id"] in missing:
            model = device["model_ref"]
            params["models"][model] = models["models"][model]
            if device["device_id"] == "PPC_SIM01":
                # 原单机仍由本地控制，只让新增的光储参与 PPC 分配。
                controller = params["models"][model]["parameters"]
                controller["participating_device_ids"].remove("WTG_SIM01")
                del controller["allocation_weights"]["WTG_SIM01"]
    conn.execute(
        "UPDATE task_data_generator SET scenario=?,model_parameters=? WHERE enabled=1",
        (json.dumps(scenario), json.dumps(params)),
    )


def _native_outlets(db: sqlite3.Connection) -> None:
    """只读仿真场使用原生协议，厂商场保留其实际 Modbus 目录。"""
    from configuration_service.offline import delivery_catalog

    disabled = json.dumps({"enabled": False, "target": {"kind": "none"}, "mappings": []})
    for suffix, device in (("", "WTG_SIM01"), ("-iec104", "WTG_I104_SIM"), ("-ads", "WTG_ADS_SIM")):
        task = "gateway:gw-g1-wtg" + suffix
        if suffix:
            db.execute(
                "UPDATE task_gateway SET device_id=?,control=? WHERE id=?", (device, disabled, task)
            )
        else:
            db.execute("UPDATE task_gateway SET control=? WHERE id=?", (disabled, task))
        rows = db.execute(
            "SELECT * FROM task_delivery WHERE retired=0 AND sink_id IN "
            "(SELECT sink_id FROM inst_sink_ext_gateway WHERE gateway_id=?)",
            (task,),
        )
        (item,) = rows.fetchall()
        data = dict(zip((col[0] for col in rows.description), item, strict=True))
        if {x["source_device_id"] for x in json.loads(data["target_mappings"])} != {device}:
            raise ValueError("native output source mismatch")
        db.execute("UPDATE task_delivery SET enabled=0,retired=1 WHERE id=?", (data["id"],))
        data["id"] += "-native"
        data["enabled"] = 1
        if suffix:
            data["target_mappings"] = json.dumps(
                [
                    {
                        "source_device_id": device,
                        "source_point_id": "active_power",
                        "variable_id": "active_power",
                    }
                ]
            )
        db.execute(
            "INSERT INTO task_delivery VALUES (" + ",".join("?" for _ in data) + ")",
            tuple(data.values()),
        )
    delivery_catalog(db, register=True)


def world_for(
    root: Path,
    profile: str,
    count: int = 0,
    *,
    field: str = "192.168.40",
    plant: str = "192.168.50",
    native_outlets: bool = False,
) -> Path:
    if native_outlets and profile != "common":
        raise ValueError("native outlets require isolated common profile")
    world = root / "world"
    if profile == "control_matrix":
        from scripts.deployment.station_bundle import build as build_station
        from tests.support.functional_preflight import matrix_targets

        with tempfile.TemporaryDirectory(dir=root) as staging:
            bundle = Path(staging) / "station"
            build_station(bundle, count=10, simulate_remote=True)
            (bundle / "candidate/dcems").rename(world)
        matrix_scope = {
            "simulation_only": True,
            "farm": "simulation",
            "catalog_sha256": hashlib.sha256((world / "data.json").read_bytes()).hexdigest(),
            "targets": matrix_targets(),
        }
        (world / "dcems-scope.json").write_text(json.dumps(matrix_scope))
    elif profile in {"capacity", "soak"}:
        from tests.support.prepare_control_e2e_supply import vendor_data
        from tests.support.prepare_e2e_supply import create

        world.mkdir(mode=0o700)
        create(
            ROOT / "deploy/windhub_configuration.sqlite3",
            world / "configuration.sqlite3",
            30 if profile == "soak" else count,
        )
        catalog = vendor_data(ROOT / "third_party/dc-ems/app/server/data.json", count=1)
        (world / "data.json").write_text(json.dumps(catalog))
    elif profile == "energy_manager_loop":
        from tests.e2e.provision_energy_manager import provision as single_world

        world.mkdir(mode=0o700)
        single_world(
            ROOT / "deploy/windhub_configuration.sqlite3",
            world / "configuration.sqlite3",
            json.loads((ROOT / "tests/e2e/energy_manager_plan.example.json").read_bytes()),
        )
    else:
        from tests.support.qualification_vendor import PROFILES

        prepare(world, manager=profile not in PROFILES)
    db = world / "configuration.sqlite3"
    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as cfg

    with closing(sqlite3.connect(db)) as conn, conn:
        # 按部署启动参数准备独立种子，实际 RPC 摘要仍须逐字匹配。
        conn.execute(
            "UPDATE serv_configuration SET hostname=id,bind_host='0.0.0.0',port=50051,"
            "sqlite_path='/app/data/configuration/configuration.sqlite3',"
            "backup_root='/app/data/configuration/backups',max_workers=16,"
            "max_concurrent_queries=64 WHERE id='configuration'"
        )
        if profile in {
            "common",
            "control",
            "control_safety",
            "dcems_control",
            "three_exit",
            "scenario_matrix",
            "business_fault",
            "full_chain_fault",
        }:
            # 和 station_bundle 一致。G1 必须交给 Commander，只有 G2 可安装到模型。
            task = "gateway:gw-g1-wtg"
            (raw,) = conn.execute("SELECT control FROM task_gateway WHERE id=?", (task,)).fetchone()
            control = json.loads(raw)
            if not control["enabled"] or control["target"]["kind"] != "commander":
                raise ValueError("G1 requires an enabled Commander target")
            control.pop("simulation", None)
            conn.execute(
                "UPDATE task_gateway SET control=? WHERE id=?", (json.dumps(control), task)
            )
        if profile == "control_safety":
            # 并发仲裁场固定可用风能，保留叶片、惯量、转矩和全部保护的真实响应。
            task = "data-generator-sim:wind-plant-physical"
            (raw,) = conn.execute(
                "SELECT scenario FROM task_data_generator WHERE id=? AND enabled=1", (task,)
            ).fetchone()
            scene = json.loads(raw)
            scene["weather"]["site-a"]["wind"].update(
                wind_speed_mean=10.0, turbulence_intensity=0.0, wind_direction=0.0
            )
            conn.execute(
                "UPDATE task_data_generator SET scenario=? WHERE id=?", (json.dumps(scene), task)
            )
        if profile == "common":
            conn.execute("UPDATE serv_gateway SET enabled=1 WHERE id='gateway-g1'")
            conn.execute("UPDATE task_gateway SET enabled=1 WHERE gateway_id='gateway-g1'")
            if native_outlets:
                _native_outlets(conn)
        if profile == "energy_manager_loop":
            # 单机回路不部署 G1。保留历史任务，只退役无接收端的网关分发，
            # 否则实时进程等待 G1 超时，连同一进程的 Redis 输出也无法启动。
            conn.execute(
                "UPDATE task_delivery SET enabled=0,retired=1 "
                "WHERE enabled=1 AND retired=0 AND delivery_mode='realtime' "
                "AND sink_id IN (SELECT sink_id FROM inst_sink_ext_gateway)"
            )
        if profile == "storage":
            _storage_sources(conn)
        if profile == "storage_levels":
            from tests.support.prepare_e2e_supply import _levels

            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            _levels(conn)
            from configuration_service.offline import delivery_catalog

            delivery_catalog(conn, register=True)
        if profile == "storage_quality":
            conn.execute("UPDATE inst_device SET ip='192.168.40.11' WHERE id='WTG_I104_SIM'")
        for old, new in (("192.168.40", field), ("192.168.50", plant)):
            if old == new:
                continue
            for table, column in (("inst_device", "ip"), ("task_gateway", "listen_host")):
                conn.execute(
                    f"UPDATE {table} SET {column}=replace({column},?,?) WHERE {column} LIKE ?",
                    (old + ".", new + ".", old + ".%"),
                )
        if (
            profile in {"storage", "storage_quality"}
            or field != "192.168.40"
            or plant != "192.168.50"
        ):
            from scripts.deployment.rebind import rebind

            rebind(conn, "-quality" if profile == "storage_quality" else "-field")
    view = ConfigurationReader(db).get_runtime_config(cfg.SERVICE_GATEWAY, "gateway-g2")
    (world / "config_hash.txt").write_text(view.config_hash + "\n")
    scope = world / "dcems-scope.json"
    if scope.exists():
        catalog = json.loads(scope.read_bytes())
        catalog["config_hash"] = view.config_hash
        scope.write_text(json.dumps(catalog, indent=2))
    manifest = world / "manifest.json"
    if profile == "control_matrix":
        metadata = json.loads(manifest.read_bytes())
        metadata["sha256"][db.name] = hashlib.sha256(db.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(metadata, indent=2) + "\n")
    db.chmod(0o644)
    return world


async def prepare_streams(url: str) -> None:
    """仅在本轮新建的 JetStream 中建立历史和死信流。"""
    import nats
    from nats.js.api import DiscardPolicy, StorageType

    client = await nats.connect(url, allow_reconnect=False)
    try:
        js = client.jetstream()
        await js.add_stream(
            name="WH_HISTORY",
            subjects=["wh.hist.batch.>"],
            storage=StorageType.FILE,
            max_bytes=4096 * 1048576,
            max_age=86400,
            discard=DiscardPolicy.OLD,
        )
        await js.add_stream(
            name="WH_DLQ",
            subjects=["wh.dlq"],
            storage=StorageType.FILE,
            max_bytes=1024 * 1048576,
            max_age=2592000,
            discard=DiscardPolicy.NEW,
        )
    finally:
        await client.close()


def prepare_broker(container: str, database: Path) -> None:
    """Kafka 禁止自动建主题。等待真实 broker 可以接受管理操作后再启动消费者。"""
    from scripts.deployment.prepare_history import plan

    for topic, count in plan(database).items():
        docker(
            "exec",
            container,
            "/opt/kafka/bin/kafka-topics.sh",
            "--bootstrap-server",
            "kafka:9092",
            "--create",
            "--if-not-exists",
            "--topic",
            topic,
            "--partitions",
            str(count),
            "--replication-factor",
            "1",
        )


def wait_channel(role: str, entry: dict[str, Any], *, timeout: float = 65) -> None:
    """保留失败角色和进程状态，避免向测试报告复制容器环境和凭据。"""
    endpoint = entry["endpoint"]
    with grpc.insecure_channel(endpoint) as channel:
        try:
            grpc.channel_ready_future(channel).result(timeout=timeout)
        except grpc.FutureTimeoutError as exc:
            try:
                state = docker(
                    "inspect",
                    "--format",
                    "{{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}",
                    entry["container"],
                )
            except (RuntimeError, OSError, subprocess.TimeoutExpired):
                state = "unknown"
            raise TimeoutError(
                f"gRPC timeout {timeout}s role={role} endpoint={endpoint} state={state}"
            ) from exc


def wait_config(entry: dict[str, Any], expected: str) -> None:
    with grpc.insecure_channel(entry["endpoint"]) as channel:
        api = rpc.ConfigurationServiceStub(channel)
        token = os.environ[entry["token_env"]]
        info = api.GetDatabaseInfo(
            common.Empty(),
            metadata=(("authorization", "Bearer " + token),),
            timeout=60,
            wait_for_ready=True,
        )
        if not info.ready or info.config_hash != expected or info.schema_version != "wind-hub":
            raise AssertionError("Configuration live identity differs from test world")


def isolate_simulation(services: dict[str, Any]) -> None:
    """只隔离供数快照。独立服务无业务卷、宿主端口和共用网络别名。"""
    for role in ("generator", "gateway_g2"):
        services[role][1]["environment"]["WIND_HUB_DG_REDIS_ENDPOINT"] = "simulation-redis:6379"
    services["simulation_redis"] = (
        "simulation-redis",
        {
            "image": services["redis"][1]["image"],
            "networks": {"windhub": {}},
            "command": ["redis-server", "--save", "", "--appendonly", "no"],
            "pull_policy": "never",
        },
    )


def start_group(
    root: Path, project: str, group: dict[str, Any], networks: dict[str, str], cleanup: ExitStack
) -> dict[str, Any]:
    specs = dict(group.values())
    volumes: dict[str, dict[str, str]] = {
        v["source"]: {}
        for spec in specs.values()
        for v in spec.get("volumes", [])
        if v["type"] == "volume"
    }
    file = root / (project + ".json")
    file.touch(mode=0o600, exist_ok=False)
    file.write_text(
        json.dumps(
            {
                "services": specs,
                "volumes": volumes,
                "networks": {key: {"external": True, "name": val} for key, val in networks.items()},
            }
        )
    )
    command = ("compose", "--env-file", "/dev/null", "-p", project, "-f", str(file))
    if docker(*command, "ps", "-aq"):
        raise RuntimeError("existing qualification project")
    cleanup.callback(docker, *command, "down", "--volumes", "--timeout", "25")
    docker(*command, "up", "-d", "--no-build")
    entries = {}
    for role, (name, spec) in group.items():
        container = docker(*command, "ps", "-q", name)
        if not container:
            raise RuntimeError(f"{role} did not start")
        state = json.loads(docker("inspect", container))[0]
        if (
            state["Config"]["Labels"]["com.docker.compose.project"] != project
            or not state["State"]["Running"]
        ):
            raise AssertionError(f"{role} ownership or state mismatch")
        entry = {"container": container, "image_id": state["Image"], "project": project}
        if spec.get("ports"):
            endpoint = docker(*command, "port", name, str(spec["ports"][0]["target"]))
            if not endpoint.startswith("127.0.0.1:"):
                raise AssertionError("nonlocal port")
            entry["endpoint"] = endpoint
        entries[role] = entry
    return entries


@contextmanager
def provision(
    suite: str, profile: str, count: int = 0, *, native_outlets: bool = False
) -> Iterator[dict[str, Any]]:
    """配置、基础设施和业务分属独立工程。异常时也仅清理当前轮资源。"""
    from tests.support.qualification_cases import cases
    from tests.support.qualification_vendor import (
        CONTROL,
        PROFILES,
        bind,
        project_scope,
        vendor_project,
        vendor_resources,
    )

    vendor_name = vendor_project(suite, profile) if profile in PROFILES else ""
    ensure_engine()
    image, sha, tag = candidate()
    suffix = vendor_name.rsplit("-", 1)[1] if vendor_name else secrets.token_hex(10)
    run = f"{suite}-{suffix}"
    prefix = f"WIND_HUB_{suite.upper()}_"
    roles = set(INFRA) | {
        "configuration",
        "generator",
        "collector",
        "gateway_g2",
        "storage",
        "sink",
    }
    if profile in {"common", "energy_manager_loop"}:
        roles.update(("energy_manager", "commander"))
    if profile == "common" or vendor_name:
        roles.add("gateway_g1")
        if profile not in {"capacity", "soak"}:
            roles.add("commander")
    with tempfile.TemporaryDirectory(prefix="windhub-" + run) as tmp, ExitStack() as cleanup:
        root = Path(tmp)
        networks: dict[str, str] = {}
        networks["device_field"], field = reserve_network(
            run, cleanup, "device_field", "192.168.40"
        )
        plant = project_scope(suite, profile)[1] if vendor_name else "192.168.50"
        if "gateway_g1" in roles and not vendor_name:
            networks["plant_control"], plant = reserve_network(run, cleanup, "plant_control", plant)
        world = world_for(
            root, profile, count, field=field, plant=plant, native_outlets=native_outlets
        )
        expected = (world / "config_hash.txt").read_text().strip()
        recordings = root / "recordings"
        recordings.mkdir()
        recordings.chmod(0o777)
        # 外层临时目录为 0700。先关闭工程，随后封存，最后删除工作副本。
        cleanup.callback(
            preserve, recordings, Path(os.environ[prefix + "EVIDENCE_DIR"]) / "recordings"
        )
        env = environment(world, "windhub-" + run, tag)
        # 厂商场景没有 EM 运行配置，Storage 只解析实际参与者的周期。
        if vendor_name:
            env.pop("AR45_EM_ID")
            env.pop("AR45_EM_ENDPOINT")
        env["G2_DEVICE_IP"] = field + ".10"
        env["G1_PLANT_IP"] = plant + ".10"
        isolated = profile in {"business_fault", "full_chain_fault"}
        services = model(
            env,
            recordings,
            roles,
            observe=frozenset({"gateway_g2", "collector"}) if isolated else frozenset(),
        )
        if isolated:
            isolate_simulation(services)
        if profile == "storage_quality":
            roles.add("quality_source")
            services["quality_source"] = (
                "quality-source",
                {
                    "image": tag,
                    "entrypoint": ["python", "/opt/quality.py"],
                    "volumes": [
                        {
                            "type": "bind",
                            "source": str(ROOT / "tests/support/qualification_quality.py"),
                            "target": "/opt/quality.py",
                            "read_only": True,
                        }
                    ],
                    "environment": {"FIELD_PREFIX": field},
                    "networks": {"device_field": {"ipv4_address": field + ".11"}},
                },
            )
        for role in roles - set(INFRA):
            services[role][1]["pull_policy"] = "never"
        vendor = vendor_resources(vendor_name, world, prefix, profile) if vendor_name else {}
        if vendor:
            networks["plant_control"] = vendor_name + "_plant_control"
            services["gateway_g1"][1]["labels"] = {"windhub.test.plant-id": vendor["plant_id"]}
        # 仅管理网允许回环映射，关闭地址伪装。
        networks["windhub"] = "windhub-" + run + "-windhub"
        ident = docker(
            "network",
            "create",
            "--opt",
            "com.docker.network.bridge.enable_ip_masquerade=false",
            "--label",
            "windhub.run=" + run,
            networks["windhub"],
        )
        cleanup.callback(docker, "network", "rm", ident)
        entries: dict[str, Any] = {}
        projects = {}
        cleanup.enter_context(patch.dict(os.environ, {}))
        for group, selected in (
            ("config", {"configuration"}),
            ("infra", set(INFRA) | ({"simulation_redis"} if isolated else set())),
            ("business", roles - set(INFRA) - {"configuration"}),
        ):
            project = f"windhub-{suite}-{group}-{secrets.token_hex(4)}-{suffix}"
            projects[group] = project
            entries.update(
                start_group(root, project, {r: services[r] for r in selected}, networks, cleanup)
            )
            for role in selected - set(INFRA) - {"simulation_redis"}:
                entry = entries[role]
                if entry["image_id"] != image:
                    raise AssertionError("unexpected application image")
                if role == "quality_source":
                    continue
                service, _, identity = SERVICES[role]
                entry.update(
                    service_id=service,
                    auth_required=True,
                    reload_authorized=True,
                    token_env=prefix + identity + "_TOKEN",
                )
                os.environ[entry["token_env"]] = env["WIND_HUB_" + identity + "_TOKEN"]
                if role in {"collector", "sink", "energy_manager"}:
                    key = role.upper() + "_CONFIG_TOKEN"
                    entry["config_token_env"] = prefix + key
                    os.environ[prefix + key] = env["WIND_HUB_" + key]
            if group == "config":
                wait_config(entries["configuration"], expected)
            if group == "infra":
                os.environ[prefix + "NATS_URL"] = "nats://" + entries["nats"]["endpoint"]
                os.environ[prefix + "REDIS_URL"] = "redis://" + entries["redis"]["endpoint"]
                os.environ[prefix + "TDENGINE_URL"] = (
                    "http://" + entries["tdengine"]["endpoint"] + "/rest/sql"
                )
                os.environ[prefix + "TDENGINE_BASIC"] = base64.b64encode(b"root:taosdata").decode()
                prepare_broker(entries["kafka"]["container"], world / "configuration.sqlite3")
                asyncio.run(prepare_streams(os.environ[prefix + "NATS_URL"]))
        for role in roles - set(INFRA) - {"quality_source"}:
            wait_channel(role, entries[role])
        # 建立 gRPC 通道不代表 Kafka 位点已经恢复，等待同一实例报告可读。
        from contracts import common_pb2_grpc as common_rpc

        storage = entries["storage"]
        with grpc.insecure_channel(storage["endpoint"]) as channel:
            stub = common_rpc.CommonServiceStub(channel)
            metadata = (("authorization", "Bearer " + os.environ[storage["token_env"]]),)
            deadline = time.monotonic() + 90
            while True:
                status = stub.GetServiceStatus(common.Empty(), metadata=metadata, timeout=5)
                if status.runtime_state == common.RUNTIME_READY:
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError(f"Storage not ready: {status.health}/{status.runtime_state}")
                time.sleep(0.5)
        os.environ[prefix + "GENERATOR_INJECT_TOKEN"] = env["WIND_HUB_GENERATOR_GATEWAY_TOKEN"]
        if profile == "energy_manager_loop":
            for key in ("ENERGY_MANAGER_CONTROL_TOKEN", "COMMANDER_ENERGY_MANAGER_TOKEN"):
                os.environ[prefix + key] = env["WIND_HUB_" + key]
            os.environ["WIND_HUB_COMMANDER_TASK_TOKEN"] = env["WIND_HUB_COMMANDER_TASK_TOKEN"]
            asyncio.run(
                prepare_tasks(
                    world, "start", single=True, commander_endpoint=entries["commander"]["endpoint"]
                )
            )
        data = cases(world, recordings, entries, prefix, profile)
        if vendor:
            os.environ[prefix + "COMMANDER_GATEWAY_TOKEN"] = env["WIND_HUB_COMMANDER_GATEWAY_TOKEN"]
            bind(world, data, entries, vendor, prefix, profile)
            if profile in CONTROL:
                os.environ["WIND_HUB_COMMANDER_TASK_TOKEN"] = env["WIND_HUB_COMMANDER_TASK_TOKEN"]
                asyncio.run(
                    prepare_tasks(
                        world,
                        "start",
                        commander_endpoint=entries["commander"]["endpoint"],
                        matrix=profile == "control_matrix",
                    )
                )
        data.update(run_id=run, isolated=True, source_sha=sha)
        if suite == "int":
            data.update(project=projects["business"], config_hash=expected, roles=entries)
        else:
            data.update(
                first_party_image_id=image,
                business_project=projects["business"],
                configuration_project=projects["config"],
                infrastructure_project=projects["infra"],
            )
            data["configuration"].update(expected_config_hash=expected, schema_version="wind-hub")
        yield data
