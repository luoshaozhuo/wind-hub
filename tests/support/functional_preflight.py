"""仅在隔离的三机模拟网络内显式建立审计流、启停 Commander 任务。"""

import argparse
import asyncio
import json
import os
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import grpc
import nats
from nats.js.api import StorageType
from nats.js.errors import NotFoundError

from commander.infrastructure.runtime_config import CommanderPlan, commander_plan
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import commander_pb2 as cmd
from contracts import commander_pb2_grpc as wire
from contracts import configuration_pb2 as cfg
from core.infrastructure.runtime_config import CurrentRuntimeConfig


def simulation_plan(root: Path, *, single: bool = False) -> CommanderPlan:
    """校验场景配置，拒绝实际场站、额外路由及非本轮版本。"""
    dto = ConfigurationReader(root / "configuration.sqlite3").get_runtime_config(
        cfg.SERVICE_COMMANDER, "commander-main"
    )
    plan = commander_plan(CurrentRuntimeConfig(dto.config_hash, dto))
    enabled = [r.device_id for r in plan.routes if r.enabled]
    if (
        plan.farm_id != "simulation"
        or plan.bind_address != "0.0.0.0:53052"
        or plan.config_hash != (root / "config_hash.txt").read_text(encoding="ascii").strip()
        or sorted(enabled)
        != (["WTG_SIM01"] if single else ["WTG_ADS_SIM", "WTG_I104_SIM", "WTG_SIM01"])
    ):
        raise ValueError("unexpected simulation routes")
    return plan


def check_vendor_mount(root: Path, mounted: Path) -> None:
    """对照本次三机配置核验厂商实际挂载文件，不签发许可或启动控制。"""
    plan = simulation_plan(root)
    scope = json.loads((root / "dcems-scope.json").read_bytes())
    data = mounted.read_bytes()
    catalog = json.loads(data)
    expected = [("gateway-g1", port) for port in (15021, 15022, 15023)]
    if (
        scope.get("simulation_only") is not True
        or scope.get("farm") != plan.farm_id
        or scope.get("config_hash") != plan.config_hash
        or data != (root / "data.json").read_bytes()
        or sha256(data).hexdigest() != scope.get("catalog_sha256")
        or [(x["serverIp1"], x["port1"]) for x in catalog["edgeServers"]] != expected
        or any(x["serverIp2"] is not None or x["port2"] is not None for x in catalog["edgeServers"])
        or [(x["deviceId"], x["serverId"]) for x in catalog["devices"]]
        != [(f"d{10000+i}", i) for i in range(1, 4)]
        or [(x["gateway"], x["port"], x["simulated_device"]) for x in scope["targets"]]
        != [
            ("gateway-g1", 15021, "WTG_SIM01"),
            ("gateway-g1", 15022, "WTG_I104_SIM"),
            ("gateway-g1", 15023, "WTG_ADS_SIM"),
        ]
    ):
        raise ValueError("DCEMS mounted catalog or simulation scope mismatch")


async def prepare(
    root: Path,
    action: str,
    *,
    nats_url: str = "nats://nats:4222",
    single: bool = False,
    commander_endpoint: str = "commander:53052",
) -> None:
    plan = simulation_plan(root, single=single)
    settings = dict(plan.settings)
    if action == "audit":
        stream, subject = settings["audit_stream"], settings["audit_subject"]
        client = await nats.connect(nats_url, allow_reconnect=False)
        try:
            js = client.jetstream()
            try:
                info = await js.stream_info(stream)
            except NotFoundError:
                info = await js.add_stream(
                    name=stream, subjects=[subject], storage=StorageType.FILE
                )
            if info.config.subjects != [subject] or info.config.storage != StorageType.FILE:
                raise RuntimeError("incompatible audit stream")
            print(stream, subject)
        finally:
            await client.close()
        return
    token = os.environ["WIND_HUB_COMMANDER_TASK_TOKEN"]
    metadata = (("authorization", "Bearer " + token),)
    running = action == "start"
    async with grpc.aio.insecure_channel(commander_endpoint) as channel:
        stub = wire.CommanderServiceStub(channel)
        for route in plan.routes:
            if not route.enabled:
                continue
            await stub.SetTaskState(
                cmd.CommandTaskAction(
                    task_id=route.task_id,
                    config_hash=plan.config_hash,
                    running=running,
                    request_id=uuid4().hex,
                ),
                metadata=metadata,
                timeout=5,
            )
            state = await stub.GetTaskState(
                cmd.CommandTaskKey(task_id=route.task_id), metadata=metadata, timeout=5
            )
            print(state.task_id, state.actual, state.pending)
            if state.desired != running or state.actual != ("RUNNING" if running else "STOPPED"):
                raise RuntimeError("Commander task not settled")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=["audit", "start", "stop", "vendor-mount"])
    parser.add_argument("--mounted", type=Path)
    options = parser.parse_args()
    if options.action == "vendor-mount":
        if not options.mounted:
            parser.error("--mounted is required")
        check_vendor_mount(options.root, options.mounted)
    else:
        asyncio.run(prepare(options.root, options.action))
