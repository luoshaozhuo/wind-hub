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


def _steps(avc: bool) -> tuple[int, int, int]:
    return (300, -300, 0) if avc else (1500, 2250, 1200)


def target(
    power: int, now: datetime, *, avc: bool = False, frequency: str = "", event_id: str = ""
) -> em.SetControlTargetRequest:
    """每次续期使用独立请求，保留五秒有效期。"""
    if power not in _steps(avc) or now.tzinfo is None:
        raise ValueError("invalid simulation step")
    order = em.SetControlTargetRequest(
        request_id=uuid4().hex,
        control_mode=em.CONTROL_MODE_AVC if avc else em.CONTROL_MODE_AGC,
        target=em.ControlTarget(q_avc_kvar=power) if avc else em.ControlTarget(p_agc_kw=power),
    )
    if frequency:
        if avc or not event_id or frequency not in ("pfr", "inr"):
            raise ValueError("invalid frequency event")
        order.control_mode = em.CONTROL_MODE_PFR if frequency == "pfr" else em.CONTROL_MODE_INR
        order.event_id = event_id
        order.action_active = True
        order.target.CopyFrom(
            em.ControlTarget(p_pfr_kw=power)
            if frequency == "pfr"
            else em.ControlTarget(p_inr_kw=power)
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


def observe(update: em.CommandExecutionUpdate, pending: set[str], *, avc: bool = False) -> None:
    """只有原命令已执行且 I/O 已结算，才从本次旁路清单移除。"""
    for item in update.items:
        if (
            not item.command_id
            or item.device_id not in DEVICES
            or item.channel != (em.CONTROL_CHANNEL_Q if avc else em.CONTROL_CHANNEL_P)
        ):
            raise RuntimeError("unexpected control identity")
        pending.add(item.command_id)
        if item.progress in (em.COMMAND_PROGRESS_PENDING, em.COMMAND_PROGRESS_ACCEPTED):
            continue
        if (
            item.progress != em.COMMAND_PROGRESS_APPLIED
            or not item.io_settled
            or item.outcome != "CONFIRMED_SUCCESS"
        ):
            raise RuntimeError("unconfirmed control execution")
        pending.remove(item.command_id)


async def run(revision: str, *, avc: bool = False, frequency: str = "") -> None:
    event_id = uuid4().hex if frequency else ""
    mode = target(
        _steps(avc)[0], datetime.now(UTC), avc=avc, frequency=frequency, event_id=event_id
    ).control_mode
    axis = em.CONTROL_CHANNEL_Q if avc else em.CONTROL_CHANNEL_P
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

        pending: set[str] = set()
        unanswered: set[str] = set()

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
                if topic == "control_execution" and frame.HasField("data"):
                    update = em.CommandExecutionUpdate()
                    if not frame.data.Unpack(update):
                        raise RuntimeError("unexpected execution frame")
                    observe(update, pending, avc=avc)
            raise RuntimeError("unexpected Watch end")

        async def enable(request: em.SetControlEnabledRequest) -> None:
            record("scope_order", request)
            unanswered.add(request.request_id)
            response = await api.SetControlEnabled(request, metadata=control, timeout=3)
            record("scope", response)
            if (
                response.request_id != request.request_id
                or not response.accepted
                or response.effective_enabled != request.enabled
            ):
                raise RuntimeError("control scope not confirmed")
            unanswered.remove(request.request_id)

        try:
            async with asyncio.TaskGroup() as group:
                watching = []
                for topic, selection in (
                    (
                        "device_control",
                        em.DeviceControlWatchFilter(
                            scope=em.SUBSCRIPTION_SCOPE_DEVICE,
                            device_ids=DEVICES,
                            channel=axis,
                            include_inputs=True,
                            include_intermediate=True,
                            include_output=True,
                        ),
                    ),
                    (
                        "control_execution",
                        em.ControlExecutionWatchFilter(
                            farm_id="simulation", device_ids=DEVICES, channel=axis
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
                            control_mode=mode,
                            enabled=True,
                        )
                    )
                    for device in DEVICES:
                        await enable(
                            em.SetControlEnabledRequest(
                                request_id=uuid4().hex,
                                scope=em.CONTROL_SCOPE_DEVICE,
                                device_id=device,
                                channel=axis,
                                enabled=True,
                            )
                        )
                    for power in _steps(avc):
                        for _ in range(15):
                            start = time.monotonic()
                            order = target(
                                power,
                                datetime.now(UTC),
                                avc=avc,
                                frequency=frequency,
                                event_id=event_id,
                            )
                            record("order", order)
                            unanswered.add(order.request_id)
                            reply = await api.SetControlTarget(order, metadata=control, timeout=2)
                            record("receipt", reply)
                            if (
                                not reply.accepted
                                or not reply.target_valid
                                or reply.request_id != order.request_id
                                or reply.accepted_target != order.target
                            ):
                                raise RuntimeError("unconfirmed control target")
                            unanswered.remove(order.request_id)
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
            if pending or unanswered:
                raise RuntimeError("unresolved control execution or scope")
        finally:
            print(
                json.dumps(
                    {
                        "kind": "unresolved",
                        "at_ns": time.time_ns(),
                        "data": {"commands": sorted(pending), "requests": sorted(unanswered)},
                    }
                ),
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("--avc", action="store_true", help="仅用于隔离 B 场独立无功试验")
    parser.add_argument("--frequency", choices=("pfr", "inr"), default="")
    args = parser.parse_args()
    asyncio.run(run(args.revision, avc=args.avc, frequency=args.frequency))
