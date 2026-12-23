"""仅在授权的隔离 EM 容器中运行三机阶跃，同窗持续采集实际分配和执行帧。"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import grpc
from google.protobuf.json_format import MessageToDict
from google.protobuf.message import Message

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as wire
from contracts import energy_manager_pb2 as em
from contracts import energy_manager_pb2_grpc as rpc

DEVICES = ("WTG_SIM01", "WTG_I104_SIM", "WTG_ADS_SIM")


def target(power: int, now: datetime) -> em.SetControlTargetRequest:
    """每次续期使用独立请求，保留五秒有效期。"""
    if power not in (1500, 2250, 1200) or now.tzinfo is None:
        raise ValueError("invalid simulation step")
    order = em.SetControlTargetRequest(
        request_id=uuid4().hex,
        control_mode=em.CONTROL_MODE_AGC,
        target=em.ControlTarget(p_agc_kw=power),
    )
    order.target_timestamp.FromDatetime(now)
    order.expires_at.FromDatetime(now + timedelta(seconds=5))
    return order


def record(kind: str, message: Message) -> None:
    print(
        json.dumps(
            {
                "at_ns": time.time_ns(),
                "kind": kind,
                "data": MessageToDict(message, preserving_proto_field_name=True),
            }
        ),
        flush=True,
    )


async def run(revision: str) -> None:
    if not re.fullmatch("[0-9a-f]{64}", revision) or os.getenv("AR100_ISOLATED") != "simulation":
        raise ValueError("requires isolated simulation and verified config hash")
    query = (("authorization", "Bearer " + os.environ["WIND_HUB_ENERGY_MANAGER_QUERY_TOKEN"]),)
    control = (("authorization", "Bearer " + os.environ["WIND_HUB_ENERGY_MANAGER_CONTROL_TOKEN"]),)
    async with grpc.aio.insecure_channel("127.0.0.1:50061") as channel:
        svc = wire.CommonServiceStub(channel)
        api = rpc.EnergyManagerServiceStub(channel)
        info = await svc.GetServiceInfo(common.Empty(), metadata=query, timeout=3)
        status = await svc.GetServiceStatus(common.Empty(), metadata=query, timeout=3)
        if (
            info.service_id != "energy-manager-main"
            or status.config_hash != revision
            or status.health != "READY"
            or not info.runtime_instance_id
        ):
            raise RuntimeError("simulation identity or health mismatch")
        record("instance", info)
        record("status", status)

        async def watch(topic: str, selection: Message, ready: asyncio.Event) -> None:
            request = common.WatchRequest(topic="energy_manager." + topic)
            request.filter.Pack(selection)
            stream = svc.Watch(request, metadata=query, timeout=150)
            await stream.initial_metadata()
            ready.set()
            async for frame in stream:
                record(topic, frame)
                if (
                    frame.HasField("gap")
                    or frame.config_hash != revision
                    or frame.runtime_instance_id != info.runtime_instance_id
                ):
                    raise RuntimeError("Watch discontinuity")
            raise RuntimeError("unexpected Watch end")

        async def enable(request: em.SetControlEnabledRequest) -> None:
            response = await api.SetControlEnabled(request, metadata=control, timeout=3)
            record("scope", response)
            if (
                response.request_id != request.request_id
                or not response.accepted
                or response.effective_enabled != request.enabled
            ):
                raise RuntimeError("control scope not confirmed")

        async with asyncio.TaskGroup() as group:
            watching = []
            for topic, selection in (
                (
                    "device_control",
                    em.DeviceControlWatchFilter(
                        scope=em.SUBSCRIPTION_SCOPE_DEVICE,
                        device_ids=DEVICES,
                        channel=em.CONTROL_CHANNEL_P,
                        include_inputs=True,
                        include_intermediate=True,
                        include_output=True,
                    ),
                ),
                (
                    "control_execution",
                    em.ControlExecutionWatchFilter(
                        farm_id="simulation", device_ids=DEVICES, channel=em.CONTROL_CHANNEL_P
                    ),
                ),
            ):
                ready = asyncio.Event()
                watching.append(group.create_task(watch(topic, selection, ready)))
                await asyncio.wait_for(ready.wait(), 5)
            try:
                await enable(
                    em.SetControlEnabledRequest(
                        request_id=uuid4().hex, scope=em.CONTROL_SCOPE_SERVICE, enabled=True
                    )
                )
                await enable(
                    em.SetControlEnabledRequest(
                        request_id=uuid4().hex,
                        scope=em.CONTROL_SCOPE_MODE,
                        control_mode=em.CONTROL_MODE_AGC,
                        enabled=True,
                    )
                )
                for device in DEVICES:
                    await enable(
                        em.SetControlEnabledRequest(
                            request_id=uuid4().hex,
                            scope=em.CONTROL_SCOPE_DEVICE,
                            device_id=device,
                            channel=em.CONTROL_CHANNEL_P,
                            enabled=True,
                        )
                    )
                for power in (1500, 2250, 1200):
                    for _ in range(15):
                        start = time.monotonic()
                        order = target(power, datetime.now(UTC))
                        record("order", order)
                        reply = await api.SetControlTarget(order, metadata=control, timeout=2)
                        record("receipt", reply)
                        if (
                            not reply.accepted
                            or not reply.target_valid
                            or reply.request_id != order.request_id
                            or reply.accepted_target != order.target
                        ):
                            raise RuntimeError("unconfirmed control target")
                        await asyncio.sleep(max(0, 2 - (time.monotonic() - start)))
            finally:
                await enable(
                    em.SetControlEnabledRequest(
                        request_id=uuid4().hex, scope=em.CONTROL_SCOPE_SERVICE, enabled=False
                    )
                )
            await asyncio.sleep(6)
            for task in watching:
                task.cancel()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    asyncio.run(run(parser.parse_args().revision))
